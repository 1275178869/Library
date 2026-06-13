"""
routers.py - 所有 API 路由（v2 全面修订）
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import List, Optional
import random

from database import get_db, User, Building, Area, Seat, Reservation, Violation, CreditLog, HogAlert
from auth import (verify_password, hash_password, create_access_token,
                  get_current_user, require_admin)
from schemas import *


# ─── 时间解析工具（兼容带Z/不带Z的ISO格式）─────────────────────────────────────
def parse_dt(s: str) -> datetime:
    """解析ISO时间字符串，统一去除时区信息当本地时间处理"""
    s = s.strip()
    # 去掉末尾 Z 或 +HH:MM 等时区后缀，统一当本地时间
    for suffix in ['Z', '+00:00', '+08:00']:
        if s.endswith(suffix):
            s = s[:-len(suffix)]
            break
    # 有些浏览器会带毫秒
    if '.' in s:
        s = s.split('.')[0]
    return datetime.fromisoformat(s)


# ─── Auth Router ──────────────────────────────────────────────────────────────
auth_router = APIRouter(prefix="/api/auth", tags=["认证"])

@auth_router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.student_id == body.student_id).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="学号或密码错误")
    token = create_access_token({"sub": user.student_id})
    return TokenResponse(access_token=token, role=user.role,
                         name=user.name, student_id=user.student_id)

@auth_router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return current_user


# ─── Buildings / Areas Router ─────────────────────────────────────────────────
venue_router = APIRouter(prefix="/api", tags=["场地"])

@venue_router.get("/buildings", response_model=List[BuildingOut])
def list_buildings(db: Session = Depends(get_db), _=Depends(get_current_user)):
    return db.query(Building).all()

@venue_router.get("/areas", response_model=List[AreaOut])
def list_areas(building_id: Optional[int] = None, db: Session = Depends(get_db),
               _=Depends(get_current_user)):
    q = db.query(Area)
    if building_id:
        q = q.filter(Area.building_id == building_id)
    result = []
    for a in q.all():
        result.append(AreaOut(id=a.id, building_id=a.building_id, floor=a.floor,
                              name=a.name, building_name=a.building.name))
    return result


# ─── Seats Router ─────────────────────────────────────────────────────────────
seat_router = APIRouter(prefix="/api/seats", tags=["座位"])

def _seat_out(s: Seat) -> SeatOut:
    return SeatOut(
        id=s.id, seat_no=s.seat_no, area_id=s.area_id,
        area_name=s.area.name if s.area else None,
        building_name=s.area.building.name if s.area and s.area.building else None,
        floor=s.area.floor if s.area else None,
        has_power=s.has_power, has_network=s.has_network,
        status=s.status, last_updated=s.last_updated,
        camera_id=s.camera_id,
    )

@seat_router.get("", response_model=List[SeatOut])
def list_seats(area_id: Optional[int] = None, status: Optional[str] = None,
               db: Session = Depends(get_db), _=Depends(get_current_user)):
    q = db.query(Seat)
    if area_id: q = q.filter(Seat.area_id == area_id)
    if status:  q = q.filter(Seat.status == status)
    return [_seat_out(s) for s in q.all()]

@seat_router.get("/{seat_id}", response_model=SeatOut)
def get_seat(seat_id: int, db: Session = Depends(get_db), _=Depends(get_current_user)):
    s = db.query(Seat).filter(Seat.id == seat_id).first()
    if not s: raise HTTPException(404, "座位不存在")
    return _seat_out(s)

@seat_router.put("/{seat_id}/status")
def update_seat_status(seat_id: int, body: SeatStatusUpdate,
                       db: Session = Depends(get_db), _=Depends(require_admin)):
    s = db.query(Seat).filter(Seat.id == seat_id).first()
    if not s: raise HTTPException(404, "座位不存在")
    valid = {"idle", "occupied", "temp_leave", "hogging", "maintenance"}
    if body.status not in valid:
        raise HTTPException(400, f"无效状态，可选: {sorted(valid)}")
    s.status = body.status
    s.last_updated = datetime.now().isoformat()
    db.commit()
    return {"code": 200, "message": "更新成功"}

@seat_router.post("")
def create_seat(body: SeatCreate, db: Session = Depends(get_db), _=Depends(require_admin)):
    area = db.query(Area).filter(Area.id == body.area_id).first()
    if not area: raise HTTPException(400, "区域不存在")
    seat = Seat(seat_no=body.seat_no, area_id=body.area_id,
                has_power=body.has_power, has_network=body.has_network,
                camera_id=body.camera_id, last_updated=datetime.now().isoformat())
    db.add(seat); db.commit(); db.refresh(seat)
    return {"code": 200, "message": "创建成功", "data": {"id": seat.id}}

@seat_router.delete("/{seat_id}")
def delete_seat(seat_id: int, db: Session = Depends(get_db), _=Depends(require_admin)):
    s = db.query(Seat).filter(Seat.id == seat_id).first()
    if not s: raise HTTPException(404, "座位不存在")
    db.delete(s); db.commit()
    return {"code": 200, "message": "删除成功"}


# ─── Reservation Router ───────────────────────────────────────────────────────
res_router = APIRouter(prefix="/api/reservations", tags=["预约"])

def _res_out(r: Reservation) -> ReservationOut:
    return ReservationOut(
        id=r.id, user_id=r.user_id,
        user_name=r.user.name if r.user else None,
        seat_id=r.seat_id,
        seat_no=r.seat.seat_no if r.seat else None,
        area_name=r.seat.area.name if r.seat and r.seat.area else None,
        start_time=r.start_time, end_time=r.end_time,
        status=r.status, checkin_time=r.checkin_time,
        checkout_time=r.checkout_time, created_at=r.created_at,
    )

def _apply_ban(user: User):
    score = user.credit_score
    days = 0
    if   score < 40: days = 90
    elif score < 60: days = 30
    elif score < 80: days = 7
    if days:
        user.is_banned = True
        user.ban_until = (datetime.now() + timedelta(days=days)).isoformat()
    else:
        user.is_banned = False
        user.ban_until = None

def _deduct_credit(db: Session, user: User, amount: int, reason: str):
    user.credit_score = max(0, user.credit_score - amount)
    db.add(CreditLog(user_id=user.id, delta=-amount, reason=reason))
    _apply_ban(user)

def _add_credit(db: Session, user: User, amount: int, reason: str):
    user.credit_score = min(100, user.credit_score + amount)
    db.add(CreditLog(user_id=user.id, delta=amount, reason=reason))
    _apply_ban(user)

@res_router.get("", response_model=List[ReservationOut])
def list_reservations(status: Optional[str] = None,
                      db: Session = Depends(get_db),
                      current_user: User = Depends(get_current_user)):
    if current_user.role == "admin":
        q = db.query(Reservation)
    else:
        q = db.query(Reservation).filter(Reservation.user_id == current_user.id)
    if status:
        q = q.filter(Reservation.status == status)
    return [_res_out(r) for r in q.order_by(Reservation.created_at.desc()).all()]

@res_router.post("")
def create_reservation(body: ReservationCreate,
                       db: Session = Depends(get_db),
                       current_user: User = Depends(get_current_user)):
    # 重新查询用户确保状态最新
    user = db.query(User).filter(User.id == current_user.id).first()

    if user.is_banned:
        ban_str = (user.ban_until or "")[:10]
        raise HTTPException(403, f"预约权限已限制至 {ban_str}（信用积分不足）")

    # 解析时间（兼容带Z的UTC和不带时区的本地时间）
    try:
        start = parse_dt(body.start_time)
        end   = parse_dt(body.end_time)
    except Exception:
        raise HTTPException(400, "时间格式错误，请重新选择")

    now = datetime.now()
    if end <= start:
        raise HTTPException(400, "结束时间必须晚于开始时间")
    if (end - start).total_seconds() > 4 * 3600:
        raise HTTPException(400, "单次预约不超过4小时")
    if (end - start).total_seconds() < 30 * 60:
        raise HTTPException(400, "预约时长至少30分钟")
    if start < now - timedelta(minutes=5):   # 允许5分钟误差
        raise HTTPException(400, "不能预约过去的时间")

    # 当日预约次数（按 start_time 所在日期统计，用字符串前10位）
    today_str = now.strftime("%Y-%m-%d")
    today_count = db.query(Reservation).filter(
        Reservation.user_id == user.id,
        Reservation.start_time >= today_str + "T00:00:00",
        Reservation.start_time <= today_str + "T23:59:59",
        Reservation.status.notin_(["cancelled", "no_show"])
    ).count()
    if today_count >= 3:
        raise HTTPException(400, "今日预约次数已达上限（3次）")

    # 规范化存储格式（去掉Z，统一用本地时间字符串）
    start_str = start.strftime("%Y-%m-%dT%H:%M:%S")
    end_str   = end.strftime("%Y-%m-%dT%H:%M:%S")

    # 用户时段冲突
    conflict = db.query(Reservation).filter(
        Reservation.user_id == user.id,
        Reservation.status.in_(["pending", "active"]),
        Reservation.start_time < end_str,
        Reservation.end_time > start_str,
    ).first()
    if conflict:
        raise HTTPException(400, f"您在此时段已有预约（{conflict.seat.seat_no if conflict.seat else ''}），请先取消或等待结束")

    # 座位时段冲突
    seat_conflict = db.query(Reservation).filter(
        Reservation.seat_id == body.seat_id,
        Reservation.status.in_(["pending", "active"]),
        Reservation.start_time < end_str,
        Reservation.end_time > start_str,
    ).first()
    if seat_conflict:
        raise HTTPException(400, "该座位在所选时段已被他人预约")

    seat = db.query(Seat).filter(Seat.id == body.seat_id).first()
    if not seat:
        raise HTTPException(404, "座位不存在")
    if seat.status == "maintenance":
        raise HTTPException(400, "该座位正在维修，暂不可预约")

    r = Reservation(user_id=user.id, seat_id=body.seat_id,
                    start_time=start_str, end_time=end_str)
    db.add(r); db.commit(); db.refresh(r)
    return {"code": 200, "message": "预约成功！请在开始时间15分钟内完成签到", "data": _res_out(r)}

@res_router.delete("/{res_id}")
def cancel_reservation(res_id: int, db: Session = Depends(get_db),
                       current_user: User = Depends(get_current_user)):
    r = db.query(Reservation).filter(Reservation.id == res_id).first()
    if not r:
        raise HTTPException(404, "预约不存在")
    if r.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(403, "无权操作")
    if r.status not in ["pending", "active"]:
        raise HTTPException(400, f"当前状态「{RES_LABELS_PY.get(r.status, r.status)}」无法取消")
    r.status = "cancelled"
    # 如果是 active 状态取消，恢复座位
    if r.status == "active":
        seat = db.query(Seat).filter(Seat.id == r.seat_id).first()
        if seat:
            seat.status = "idle"
            seat.last_updated = datetime.now().isoformat()
    db.commit()
    return {"code": 200, "message": "预约已取消"}

RES_LABELS_PY = {
    "pending": "待签到", "active": "使用中", "completed": "已完成",
    "cancelled": "已取消", "no_show": "未签到"
}

@res_router.post("/{res_id}/checkin")
def checkin(res_id: int, db: Session = Depends(get_db),
            current_user: User = Depends(get_current_user)):
    r = db.query(Reservation).filter(
        Reservation.id == res_id,
        Reservation.user_id == current_user.id
    ).first()
    if not r:
        raise HTTPException(404, "预约不存在")
    if r.status != "pending":
        raise HTTPException(400, f"当前状态「{RES_LABELS_PY.get(r.status, r.status)}」，无法签到")

    now = datetime.now()
    start = parse_dt(r.start_time)
    end   = parse_dt(r.end_time)

    # 可以在开始前15分钟到结束前签到
    earliest = start - timedelta(minutes=15)
    if now < earliest:
        wait_mins = int((earliest - now).total_seconds() / 60)
        raise HTTPException(400, f"距预约开始还有 {wait_mins} 分钟，请届时再签到")
    if now >= end:
        raise HTTPException(400, "预约时段已结束，无法签到")

    r.status = "active"
    r.checkin_time = now.isoformat()
    seat = db.query(Seat).filter(Seat.id == r.seat_id).first()
    if seat:
        seat.status = "occupied"
        seat.last_updated = now.isoformat()
    db.commit()
    return {"code": 200, "message": "签到成功！"}

@res_router.post("/{res_id}/checkout")
def checkout(res_id: int, db: Session = Depends(get_db),
             current_user: User = Depends(get_current_user)):
    r = db.query(Reservation).filter(
        Reservation.id == res_id,
        Reservation.user_id == current_user.id
    ).first()
    if not r:
        raise HTTPException(404, "预约不存在")
    if r.status != "active":
        raise HTTPException(400, f"当前状态「{RES_LABELS_PY.get(r.status, r.status)}」，无法签退")

    now = datetime.now()
    r.status = "completed"
    r.checkout_time = now.isoformat()

    # 完整使用奖励 +1
    user = db.query(User).filter(User.id == current_user.id).first()
    _add_credit(db, user, 1, f"完整使用座位（预约#{r.id}）")

    seat = db.query(Seat).filter(Seat.id == r.seat_id).first()
    if seat:
        seat.status = "idle"
        seat.last_updated = now.isoformat()
    db.commit()
    return {"code": 200, "message": "签退成功，积分 +1 ！"}

@res_router.get("/available/slots")
def available_slots(seat_id: int, date: str, db: Session = Depends(get_db),
                    _=Depends(get_current_user)):
    day_start = f"{date}T00:00:00"
    day_end   = f"{date}T23:59:59"
    taken = db.query(Reservation).filter(
        Reservation.seat_id == seat_id,
        Reservation.status.in_(["pending", "active"]),
        Reservation.start_time >= day_start,
        Reservation.start_time <= day_end,
    ).all()
    return {"code": 200, "data": [{"start": r.start_time, "end": r.end_time} for r in taken]}


# ─── User / Credit Router ─────────────────────────────────────────────────────
user_router = APIRouter(prefix="/api/users", tags=["用户"])

@user_router.get("", response_model=List[UserOut])
def list_users(db: Session = Depends(get_db), _=Depends(require_admin)):
    return db.query(User).all()

@user_router.get("/me/credit")
def my_credit(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    # 重新查询确保数据最新
    user = db.query(User).filter(User.id == current_user.id).first()
    logs = db.query(CreditLog).filter(CreditLog.user_id == user.id)\
             .order_by(CreditLog.id.desc()).limit(20).all()
    violations = db.query(Violation).filter(Violation.user_id == user.id)\
                   .order_by(Violation.id.desc()).all()
    return {
        "code": 200,
        "data": {
            "credit_score": user.credit_score,
            "is_banned": user.is_banned,
            "ban_until": user.ban_until,
            "logs": [{"delta": l.delta, "reason": l.reason, "created_at": l.created_at} for l in logs],
            "violations": [ViolationOut.model_validate(v) for v in violations],
        }
    }

@user_router.put("/{user_id}/credit")
def adjust_credit(user_id: int, body: CreditAdjust,
                  db: Session = Depends(get_db), _=Depends(require_admin)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user: raise HTTPException(404, "用户不存在")
    if body.delta >= 0:
        _add_credit(db, user, body.delta, body.reason)
    else:
        _deduct_credit(db, user, abs(body.delta), body.reason)
    db.commit()
    return {"code": 200, "message": f"积分已调整 {body.delta:+d}，当前积分：{user.credit_score}"}

@user_router.get("/{user_id}/violations", response_model=List[ViolationOut])
def user_violations(user_id: int, db: Session = Depends(get_db), _=Depends(require_admin)):
    vs = db.query(Violation).filter(Violation.user_id == user_id).order_by(Violation.id.desc()).all()
    result = []
    for v in vs:
        vo = ViolationOut.model_validate(v)
        vo.user_name = v.user.name if v.user else None
        result.append(vo)
    return result


# ─── Violations / Appeal Router ───────────────────────────────────────────────
vio_router = APIRouter(prefix="/api/violations", tags=["违规"])

@vio_router.get("", response_model=List[ViolationOut])
def list_violations(db: Session = Depends(get_db), _=Depends(require_admin)):
    vs = db.query(Violation).order_by(Violation.id.desc()).all()
    result = []
    for v in vs:
        vo = ViolationOut.model_validate(v)
        vo.user_name = v.user.name if v.user else None
        result.append(vo)
    return result

@vio_router.post("/{vio_id}/appeal")
def submit_appeal(vio_id: int, body: AppealRequest,
                  db: Session = Depends(get_db),
                  current_user: User = Depends(get_current_user)):
    v = db.query(Violation).filter(
        Violation.id == vio_id,
        Violation.user_id == current_user.id
    ).first()
    if not v: raise HTTPException(404, "违规记录不存在")
    if v.appealed: raise HTTPException(400, "已提交过申诉，请等待处理结果")
    v.appealed = True
    v.appeal_result = "pending"
    v.appeal_note = body.appeal_note
    db.commit()
    return {"code": 200, "message": "申诉已提交，管理员将在24小时内处理"}

@vio_router.put("/{vio_id}/appeal")
def review_appeal(vio_id: int, body: AppealReview,
                  db: Session = Depends(get_db), _=Depends(require_admin)):
    v = db.query(Violation).filter(Violation.id == vio_id).first()
    if not v: raise HTTPException(404, "违规记录不存在")
    if body.result not in ("approved", "rejected"):
        raise HTTPException(400, "result 必须为 approved 或 rejected")
    v.appeal_result = body.result
    if body.note:
        v.appeal_note = body.note
    if body.result == "approved":
        user = db.query(User).filter(User.id == v.user_id).first()
        if user:
            _add_credit(db, user, v.credit_deducted, f"申诉通过-撤销违规#{v.id}")
    db.commit()
    return {"code": 200, "message": "审核完成" + ("，积分已恢复" if body.result == "approved" else "")}


# ─── HogAlert Router ──────────────────────────────────────────────────────────
alert_router = APIRouter(prefix="/api/alerts", tags=["预警"])

@alert_router.get("", response_model=List[HogAlertOut])
def list_alerts(status: Optional[str] = None, db: Session = Depends(get_db),
                _=Depends(require_admin)):
    q = db.query(HogAlert)
    if status: q = q.filter(HogAlert.status == status)
    result = []
    for a in q.order_by(HogAlert.detected_at.desc()).all():
        ao = HogAlertOut.model_validate(a)
        if a.seat:
            ao.seat_no = a.seat.seat_no
            ao.area_name = a.seat.area.name if a.seat.area else None
        result.append(ao)
    return result

@alert_router.post("/{alert_id}/resolve")
def resolve_alert(alert_id: int, db: Session = Depends(get_db),
                  admin=Depends(require_admin)):
    a = db.query(HogAlert).filter(HogAlert.id == alert_id).first()
    if not a: raise HTTPException(404, "预警不存在")
    if a.status == "resolved":
        raise HTTPException(400, "该预警已处理")
    a.status = "resolved"
    a.resolved_at = datetime.now().isoformat()
    a.handled_by = admin.id
    seat = db.query(Seat).filter(Seat.id == a.seat_id).first()
    if seat:
        seat.status = "idle"
        seat.last_updated = datetime.now().isoformat()
    db.commit()
    return {"code": 200, "message": "预警已处理，座位已释放"}

@alert_router.post("/simulate")
def simulate_hog(seat_id: int, db: Session = Depends(get_db), _=Depends(require_admin)):
    seat = db.query(Seat).filter(Seat.id == seat_id).first()
    if not seat: raise HTTPException(404, "座位不存在")
    now = datetime.now().isoformat()
    seat.status = "hogging"
    seat.last_updated = now
    alert = HogAlert(seat_id=seat_id, detected_at=now, alerted_at=now, status="active")
    db.add(alert); db.commit()
    return {"code": 200, "message": f"已模拟座位 {seat.seat_no} 占座预警"}


# ─── Stats Router ─────────────────────────────────────────────────────────────
stats_router = APIRouter(prefix="/api/stats", tags=["统计"])

@stats_router.get("/overview", response_model=OverviewStats)
def overview(db: Session = Depends(get_db), _=Depends(get_current_user)):
    seats = db.query(Seat).all()
    total = len(seats)
    by_status: dict = {}
    for s in seats:
        by_status[s.status] = by_status.get(s.status, 0) + 1

    today_str = datetime.now().strftime("%Y-%m-%d")
    today_res = db.query(Reservation).filter(
        Reservation.created_at >= today_str + "T00:00:00"
    ).count()
    active_alerts = db.query(HogAlert).filter(HogAlert.status == "active").count()
    total_users   = db.query(User).filter(User.role == "student").count()

    occupied = by_status.get("occupied", 0) + by_status.get("temp_leave", 0)
    usage_rate = round(occupied / total * 100, 1) if total > 0 else 0.0

    return OverviewStats(
        total_seats=total,
        idle_seats=by_status.get("idle", 0),
        occupied_seats=by_status.get("occupied", 0),
        temp_leave_seats=by_status.get("temp_leave", 0),
        hogging_seats=by_status.get("hogging", 0),
        maintenance_seats=by_status.get("maintenance", 0),
        usage_rate=usage_rate,
        today_reservations=today_res,
        active_alerts=active_alerts,
        total_users=total_users,
    )

@stats_router.get("/usage")
def usage_stats(db: Session = Depends(get_db), _=Depends(require_admin)):
    result = []
    for area in db.query(Area).all():
        seats = db.query(Seat).filter(Seat.area_id == area.id).all()
        total = len(seats)
        occupied = sum(1 for s in seats if s.status in ["occupied", "temp_leave"])
        result.append({
            "area_id": area.id,
            "area_name": area.name,
            "building": area.building.name,
            "floor": area.floor,
            "total": total,
            "occupied": occupied,
            "rate": round(occupied / total * 100, 1) if total > 0 else 0,
        })
    return {"code": 200, "data": result}

@stats_router.get("/violations")
def violation_stats(db: Session = Depends(get_db), _=Depends(require_admin)):
    from sqlalchemy import func
    rows = db.query(Violation.type, func.count(Violation.id)).group_by(Violation.type).all()
    return {"code": 200, "data": [{"type": r[0], "count": r[1]} for r in rows]}

# 缓存当天的高峰数据，同一天内保持不变
_peak_cache: dict = {}

@stats_router.get("/peak")
def peak_stats(db: Session = Depends(get_db), _=Depends(get_current_user)):
    today = datetime.now().strftime("%Y-%m-%d")
    if today not in _peak_cache:
        # 用日期字符串做随机种子，保证同一天数据相同
        rng = random.Random(today)
        hours = list(range(8, 22))
        base  = [20, 35, 55, 72, 85, 90, 88, 75, 60, 78, 92, 95, 88, 65]
        data  = [{"hour": f"{h:02d}:00", "usage_rate": base[i] + rng.randint(-5, 5)}
                 for i, h in enumerate(hours)]
        # 清除旧日期缓存
        _peak_cache.clear()
        _peak_cache[today] = data
    return {"code": 200, "data": _peak_cache[today]}
