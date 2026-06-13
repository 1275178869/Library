"""
simulator.py - AI 座位状态模拟器（替代真实 YOLOv8 推理）
每5秒随机更新部分座位状态，模拟摄像头检测结果
"""
import random
from datetime import datetime, timedelta
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy.orm import Session
from database import SessionLocal, Seat, HogAlert, Reservation, User, Violation, CreditLog

scheduler = AsyncIOScheduler()

# Track how long each seat has been in temp_leave (seat_id -> datetime)
_temp_leave_start: dict[int, datetime] = {}
# Track which seats already have active hog alert
_alerted_seats: set[int] = set()


def _deduct_and_log(db: Session, user: User, amount: int, reason: str):
    user.credit_score = max(0, user.credit_score - amount)
    db.add(CreditLog(user_id=user.id, delta=-amount, reason=reason))
    # apply ban
    score = user.credit_score
    days = 0
    if score < 40: days = 90
    elif score < 60: days = 30
    elif score < 80: days = 7
    if days:
        user.is_banned = True
        user.ban_until = (datetime.now() + timedelta(days=days)).isoformat()


def tick_seat_simulation():
    """每5秒执行一次 – 模拟 AI 检测结果"""
    db: Session = SessionLocal()
    try:
        seats = db.query(Seat).filter(Seat.status != "maintenance").all()
        now = datetime.now()

        for seat in seats:
            # randomly shift status occasionally
            roll = random.random()

            if seat.status == "idle":
                if roll < 0.05:   # 5% chance someone sits down
                    seat.status = "occupied"
                    seat.last_updated = now.isoformat()

            elif seat.status == "occupied":
                if roll < 0.03:   # 3% leave temporarily
                    seat.status = "temp_leave"
                    seat.last_updated = now.isoformat()
                    _temp_leave_start[seat.id] = now
                elif roll < 0.01: # 1% finish and leave
                    seat.status = "idle"
                    seat.last_updated = now.isoformat()

            elif seat.status == "temp_leave":
                leave_start = _temp_leave_start.get(seat.id, now)
                minutes_away = (now - leave_start).total_seconds() / 60

                if roll < 0.15:   # 15% come back
                    seat.status = "occupied"
                    seat.last_updated = now.isoformat()
                    _temp_leave_start.pop(seat.id, None)
                elif minutes_away >= 15 and seat.id not in _alerted_seats:
                    # Escalate to hogging
                    seat.status = "hogging"
                    seat.last_updated = now.isoformat()
                    alert = HogAlert(
                        seat_id=seat.id,
                        detected_at=leave_start.isoformat(),
                        alerted_at=now.isoformat(),
                        status="active"
                    )
                    db.add(alert)
                    _alerted_seats.add(seat.id)

            elif seat.status == "hogging":
                if roll < 0.08:   # 8% someone shows up and resolves it
                    seat.status = "idle"
                    seat.last_updated = now.isoformat()
                    _alerted_seats.discard(seat.id)
                    _temp_leave_start.pop(seat.id, None)
                    # Auto-resolve associated alert
                    alert = db.query(HogAlert).filter(
                        HogAlert.seat_id == seat.id,
                        HogAlert.status == "active"
                    ).first()
                    if alert:
                        alert.status = "resolved"
                        alert.resolved_at = now.isoformat()

        db.commit()
    except Exception as e:
        db.rollback()
        print(f"[Simulator] Error: {e}")
    finally:
        db.close()


def tick_reservation_check():
    """每分钟执行 – 检查预约超时未签到"""
    db: Session = SessionLocal()
    try:
        now = datetime.now()
        # Find pending reservations where start_time + 15min has passed
        deadline = (now - timedelta(minutes=15)).isoformat()
        overdue = db.query(Reservation).filter(
            Reservation.status == "pending",
            Reservation.start_time <= deadline,
        ).all()

        for r in overdue:
            r.status = "no_show"
            user = db.query(User).filter(User.id == r.user_id).first()
            if user:
                _deduct_and_log(db, user, 10, f"预约未签到（预约ID:{r.id}）")
                db.add(Violation(
                    user_id=user.id,
                    reservation_id=r.id,
                    type="no_show",
                    description="预约开始15分钟后仍未签到，系统自动记录违规",
                    credit_deducted=10
                ))

        # Auto-complete reservations past end_time
        past_end = db.query(Reservation).filter(
            Reservation.status == "active",
            Reservation.end_time <= now.isoformat(),
        ).all()
        for r in past_end:
            r.status = "completed"
            r.checkout_time = now.isoformat()
            seat = db.query(Seat).filter(Seat.id == r.seat_id).first()
            if seat:
                seat.status = "idle"
                seat.last_updated = now.isoformat()

        db.commit()
    except Exception as e:
        db.rollback()
        print(f"[ReservationCheck] Error: {e}")
    finally:
        db.close()


def tick_monthly_reset():
    """每月1日重置积分"""
    db: Session = SessionLocal()
    try:
        users = db.query(User).filter(User.role == "student").all()
        for u in users:
            u.credit_score = 100
            u.is_banned = False
            u.ban_until = None
            db.add(CreditLog(user_id=u.id, delta=0, reason="月度积分重置"))
        db.commit()
        print("[Monthly] Credit scores reset")
    except Exception as e:
        db.rollback()
    finally:
        db.close()


def start_scheduler():
    scheduler.add_job(tick_seat_simulation,   "interval", seconds=5,  id="sim")
    scheduler.add_job(tick_reservation_check, "interval", minutes=1,  id="res_check")
    scheduler.add_job(tick_monthly_reset, "cron", day=1, hour=0, minute=0, id="monthly")
    scheduler.start()
    print("✅ Scheduler started")
