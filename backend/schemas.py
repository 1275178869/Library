"""
schemas.py - Pydantic 请求/响应模型
"""
from pydantic import BaseModel
from typing import Optional, List


# ─── Auth ─────────────────────────────────────────────────────────────────────
class LoginRequest(BaseModel):
    student_id: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    name: str
    student_id: str

class UserOut(BaseModel):
    id: int
    student_id: str
    name: str
    role: str
    credit_score: int
    is_banned: bool
    ban_until: Optional[str]
    created_at: str
    class Config: from_attributes = True


# ─── Building / Area ──────────────────────────────────────────────────────────
class BuildingOut(BaseModel):
    id: int; name: str
    class Config: from_attributes = True

class AreaOut(BaseModel):
    id: int; building_id: int; floor: int; name: str
    building_name: Optional[str] = None
    class Config: from_attributes = True


# ─── Seat ─────────────────────────────────────────────────────────────────────
class SeatOut(BaseModel):
    id: int
    seat_no: str
    area_id: int
    area_name: Optional[str] = None
    building_name: Optional[str] = None
    floor: Optional[int] = None
    has_power: bool
    has_network: bool
    status: str
    last_updated: str
    camera_id: Optional[str]
    class Config: from_attributes = True

class SeatStatusUpdate(BaseModel):
    status: str

class SeatCreate(BaseModel):
    seat_no: str
    area_id: int
    has_power: bool = False
    has_network: bool = False
    camera_id: Optional[str] = None


# ─── Reservation ──────────────────────────────────────────────────────────────
class ReservationCreate(BaseModel):
    seat_id: int
    start_time: str   # ISO8601
    end_time: str

class ReservationOut(BaseModel):
    id: int
    user_id: int
    user_name: Optional[str] = None
    seat_id: int
    seat_no: Optional[str] = None
    area_name: Optional[str] = None
    start_time: str
    end_time: str
    status: str
    checkin_time: Optional[str]
    checkout_time: Optional[str]
    created_at: str
    class Config: from_attributes = True


# ─── Violation ────────────────────────────────────────────────────────────────
class ViolationOut(BaseModel):
    id: int
    user_id: int
    user_name: Optional[str] = None
    reservation_id: Optional[int]
    type: str
    description: Optional[str]
    credit_deducted: int
    created_at: str
    appealed: bool
    appeal_result: Optional[str]
    appeal_note: Optional[str]
    class Config: from_attributes = True

class AppealRequest(BaseModel):
    appeal_note: str

class AppealReview(BaseModel):
    result: str   # approved / rejected
    note: Optional[str] = None


# ─── Credit ───────────────────────────────────────────────────────────────────
class CreditLogOut(BaseModel):
    id: int; delta: int; reason: str; created_at: str
    class Config: from_attributes = True

class CreditAdjust(BaseModel):
    delta: int
    reason: str


# ─── HogAlert ─────────────────────────────────────────────────────────────────
class HogAlertOut(BaseModel):
    id: int
    seat_id: int
    seat_no: Optional[str] = None
    area_name: Optional[str] = None
    detected_at: str
    alerted_at: Optional[str]
    resolved_at: Optional[str]
    status: str
    handled_by: Optional[int]
    class Config: from_attributes = True


# ─── Stats ────────────────────────────────────────────────────────────────────
class OverviewStats(BaseModel):
    total_seats: int
    idle_seats: int
    occupied_seats: int
    temp_leave_seats: int
    hogging_seats: int
    maintenance_seats: int
    usage_rate: float
    today_reservations: int
    active_alerts: int
    total_users: int


# ─── Generic ──────────────────────────────────────────────────────────────────
class Response(BaseModel):
    code: int = 200
    message: str = "success"
    data: Optional[object] = None
