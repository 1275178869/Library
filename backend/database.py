"""
database.py - SQLAlchemy 数据库模型定义 + 初始化
"""
from sqlalchemy import (
    create_engine, Column, Integer, String, Text,
    ForeignKey, DateTime, Boolean, Float
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker
from datetime import datetime

DATABASE_URL = "sqlite:///./library.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ─── Models ───────────────────────────────────────────────────────────────────

class User(Base):
    __tablename__ = "users"
    id            = Column(Integer, primary_key=True, index=True)
    student_id    = Column(String(32), unique=True, index=True, nullable=False)
    name          = Column(String(64), nullable=False)
    password_hash = Column(String(256), nullable=False)
    role          = Column(String(16), default="student")   # student / admin
    credit_score  = Column(Integer, default=100)
    is_banned     = Column(Boolean, default=False)
    ban_until     = Column(String(32), nullable=True)
    created_at    = Column(String(32), default=lambda: datetime.now().isoformat())

    reservations = relationship("Reservation", back_populates="user")
    violations   = relationship("Violation",   back_populates="user")
    credit_logs  = relationship("CreditLog",   back_populates="user")


class Building(Base):
    __tablename__ = "buildings"
    id   = Column(Integer, primary_key=True, index=True)
    name = Column(String(32), nullable=False)
    areas = relationship("Area", back_populates="building")


class Area(Base):
    __tablename__ = "areas"
    id          = Column(Integer, primary_key=True, index=True)
    building_id = Column(Integer, ForeignKey("buildings.id"), nullable=False)
    floor       = Column(Integer, nullable=False)
    name        = Column(String(64), nullable=False)
    building    = relationship("Building", back_populates="areas")
    seats       = relationship("Seat", back_populates="area")


class Seat(Base):
    __tablename__ = "seats"
    id           = Column(Integer, primary_key=True, index=True)
    seat_no      = Column(String(32), nullable=False)
    area_id      = Column(Integer, ForeignKey("areas.id"), nullable=False)
    has_power    = Column(Boolean, default=False)
    has_network  = Column(Boolean, default=False)
    # idle / occupied / temp_leave / hogging / maintenance
    status       = Column(String(32), default="idle")
    last_updated = Column(String(32), default=lambda: datetime.now().isoformat())
    camera_id    = Column(String(32), nullable=True)

    area         = relationship("Area", back_populates="seats")
    reservations = relationship("Reservation", back_populates="seat")
    hog_alerts   = relationship("HogAlert", back_populates="seat")


class Reservation(Base):
    __tablename__ = "reservations"
    id            = Column(Integer, primary_key=True, index=True)
    user_id       = Column(Integer, ForeignKey("users.id"), nullable=False)
    seat_id       = Column(Integer, ForeignKey("seats.id"), nullable=False)
    start_time    = Column(String(32), nullable=False)
    end_time      = Column(String(32), nullable=False)
    # pending / active / completed / cancelled / no_show
    status        = Column(String(32), default="pending")
    checkin_time  = Column(String(32), nullable=True)
    checkout_time = Column(String(32), nullable=True)
    created_at    = Column(String(32), default=lambda: datetime.now().isoformat())

    user = relationship("User", back_populates="reservations")
    seat = relationship("Seat", back_populates="reservations")
    violations = relationship("Violation", back_populates="reservation")


class Violation(Base):
    __tablename__ = "violations"
    id               = Column(Integer, primary_key=True, index=True)
    user_id          = Column(Integer, ForeignKey("users.id"), nullable=False)
    reservation_id   = Column(Integer, ForeignKey("reservations.id"), nullable=True)
    type             = Column(String(32), nullable=False)  # no_show / hogging / early_leave
    description      = Column(Text, nullable=True)
    credit_deducted  = Column(Integer, default=10)
    created_at       = Column(String(32), default=lambda: datetime.now().isoformat())
    appealed         = Column(Boolean, default=False)
    appeal_result    = Column(String(16), nullable=True)   # pending / approved / rejected
    appeal_note      = Column(Text, nullable=True)

    user        = relationship("User",        back_populates="violations")
    reservation = relationship("Reservation", back_populates="violations")


class CreditLog(Base):
    __tablename__ = "credit_logs"
    id         = Column(Integer, primary_key=True, index=True)
    user_id    = Column(Integer, ForeignKey("users.id"), nullable=False)
    delta      = Column(Integer, nullable=False)
    reason     = Column(String(256), nullable=False)
    created_at = Column(String(32), default=lambda: datetime.now().isoformat())

    user = relationship("User", back_populates="credit_logs")


class HogAlert(Base):
    __tablename__ = "hog_alerts"
    id          = Column(Integer, primary_key=True, index=True)
    seat_id     = Column(Integer, ForeignKey("seats.id"), nullable=False)
    detected_at = Column(String(32), nullable=False)
    alerted_at  = Column(String(32), nullable=True)
    resolved_at = Column(String(32), nullable=True)
    status      = Column(String(16), default="active")   # active / resolved
    handled_by  = Column(Integer, ForeignKey("users.id"), nullable=True)

    seat = relationship("Seat", back_populates="hog_alerts")


class Camera(Base):
    __tablename__ = "cameras"
    id             = Column(String(32), primary_key=True)
    area_id        = Column(Integer, ForeignKey("areas.id"), nullable=False)
    location_desc  = Column(String(128), nullable=True)
    is_online      = Column(Boolean, default=True)
    last_heartbeat = Column(String(32), default=lambda: datetime.now().isoformat())


# ─── Init DB ──────────────────────────────────────────────────────────────────

def init_db():
    Base.metadata.create_all(bind=engine)
    _seed()


def _seed():
    import warnings, hashlib, base64
    warnings.filterwarnings("ignore")
    # Use sha256_crypt to avoid bcrypt version issues in seed data
    # Auth login still uses bcrypt via passlib (works fine at runtime)
    from passlib.context import CryptContext
    try:
        pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")
        # quick test to see if bcrypt works
        pwd_ctx.hash("test")
    except Exception:
        pwd_ctx = CryptContext(schemes=["sha256_crypt"], deprecated="auto")
    db = SessionLocal()
    try:
        if db.query(User).count() > 0:
            return  # already seeded

        # Buildings
        bA = Building(name="A栋"); bB = Building(name="B栋"); bC = Building(name="C栋")
        db.add_all([bA, bB, bC]); db.flush()

        # Areas
        areas_data = [
            (bA.id, 1, "东阅览室"), (bA.id, 2, "西阅览室"),
            (bB.id, 1, "电子阅览室"), (bB.id, 2, "研讨室"),
            (bC.id, 1, "自习室A"), (bC.id, 2, "自习室B"),
        ]
        area_objs = [Area(building_id=bd, floor=fl, name=nm) for bd, fl, nm in areas_data]
        db.add_all(area_objs); db.flush()

        # Seats – 20 per area
        import random
        statuses = ["idle", "idle", "idle", "occupied", "temp_leave"]
        seats = []
        for area in area_objs:
            for i in range(1, 21):
                seats.append(Seat(
                    seat_no=f"{area.name[:1]}{area.floor}-{i:03d}",
                    area_id=area.id,
                    has_power=random.choice([True, False]),
                    has_network=random.choice([True, False]),
                    status=random.choice(statuses),
                    last_updated=datetime.now().isoformat(),
                ))
        db.add_all(seats); db.flush()

        # Users
        users = [
            User(student_id="admin001",      name="陈思琪", password_hash=pwd_ctx.hash("admin123"),  role="admin",   credit_score=100),
            User(student_id="225150501021",   name="张明",   password_hash=pwd_ctx.hash("pass1234"),  role="student", credit_score=100),
            User(student_id="225150501022",   name="张芳",   password_hash=pwd_ctx.hash("pass1234"),  role="student", credit_score=95),
            User(student_id="225150501023",   name="王磊",   password_hash=pwd_ctx.hash("pass1234"),  role="student", credit_score=97),
            User(student_id="225150501024",   name="赵羽铜", password_hash=pwd_ctx.hash("pass1234"),  role="student", credit_score=98),
            User(student_id="225150501056",   name="刘浩",   password_hash=pwd_ctx.hash("pass1234"),  role="student", credit_score=45),
        ]
        db.add_all(users); db.flush()

        # 对低积分用户自动设置限制状态
        from datetime import timedelta
        for u in users:
            score = u.credit_score
            days = 0
            if   score < 40: days = 90
            elif score < 60: days = 30
            elif score < 80: days = 7
            if days:
                u.is_banned = True
                u.ban_until = (datetime.now() + timedelta(days=days)).isoformat()

        # Sample violations
        db.add(Violation(user_id=users[2].id, type="no_show",  description="预约未签到", credit_deducted=10))
        db.add(Violation(user_id=users[5].id, type="no_show",  description="预约未签到", credit_deducted=10))
        db.add(Violation(user_id=users[5].id, type="hogging",  description="占座超15分钟", credit_deducted=10))

        # Credit logs
        db.add(CreditLog(user_id=users[2].id, delta=-10, reason="预约未签到（违规）"))
        db.add(CreditLog(user_id=users[5].id, delta=-10, reason="预约未签到（违规）"))
        db.add(CreditLog(user_id=users[5].id, delta=-10, reason="占座超时（违规）"))

        # Cameras
        for i, area in enumerate(area_objs):
            db.add(Camera(id=f"CAM-{i+1:03d}", area_id=area.id,
                          location_desc=f"{area.name}监控摄像头", is_online=True,
                          last_heartbeat=datetime.now().isoformat()))

        db.commit()
        print("✅ Database seeded successfully")
    except Exception as e:
        db.rollback()
        print(f"Seed error: {e}")
    finally:
        db.close()
