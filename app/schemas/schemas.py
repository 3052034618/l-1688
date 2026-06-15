from datetime import datetime
from typing import Optional, List, Any

from pydantic import BaseModel

from app.models.models import UserRole, ScheduleStatus, OrderStatus, RestockStatus, MemberTier, NotificationType, PointType


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str
    password: str
    phone: Optional[str] = None
    role: UserRole = UserRole.member


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: int
    username: str
    role: UserRole


class UserOut(BaseModel):
    id: int
    username: str
    role: UserRole
    phone: Optional[str]
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class MovieCreate(BaseModel):
    title: str
    duration: int
    genre: Optional[str] = None
    director: Optional[str] = None
    rating: Optional[float] = 0.0
    description: Optional[str] = None
    poster_url: Optional[str] = None


class MovieUpdate(BaseModel):
    title: Optional[str] = None
    duration: Optional[int] = None
    genre: Optional[str] = None
    director: Optional[str] = None
    rating: Optional[float] = None
    status: Optional[str] = None
    description: Optional[str] = None
    poster_url: Optional[str] = None


class MovieOut(BaseModel):
    id: int
    title: str
    duration: int
    genre: Optional[str]
    director: Optional[str]
    rating: Optional[float]
    status: str
    description: Optional[str]
    poster_url: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class HallCreate(BaseModel):
    name: str
    capacity: int
    hall_type: Optional[str] = None


class HallOut(BaseModel):
    id: int
    name: str
    capacity: int
    hall_type: Optional[str]
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class SeatOut(BaseModel):
    id: int
    hall_id: int
    row_label: str
    col_num: int
    seat_type: str
    is_active: bool

    class Config:
        from_attributes = True


class ScheduleCreate(BaseModel):
    movie_id: int
    hall_id: int
    start_time: datetime
    price: float


class ScheduleRecommendRequest(BaseModel):
    movie_id: int
    hall_id: Optional[int] = None
    date: str
    preferred_time: Optional[str] = None


class RecommendedSlot(BaseModel):
    hall_id: int
    hall_name: str
    start_time: datetime
    end_time: datetime
    score: float
    reason: str


class ScheduleRecommendResponse(BaseModel):
    movie_title: str
    movie_duration: int
    recommended_slots: List[RecommendedSlot]
    alternative_slots: Optional[List[RecommendedSlot]] = None


class ScheduleOut(BaseModel):
    id: int
    movie_id: int
    hall_id: int
    start_time: datetime
    end_time: datetime
    price: float
    status: ScheduleStatus
    attendance_rate: float
    created_at: datetime

    class Config:
        from_attributes = True


class ScheduleDetailOut(ScheduleOut):
    movie: Optional[MovieOut] = None
    hall: Optional[HallOut] = None


class LockSeatsRequest(BaseModel):
    schedule_id: int
    seat_ids: List[int]


class SeatStatusOut(BaseModel):
    seat_id: int
    row_label: str
    col_num: int
    seat_type: str
    status: str
    locked_by: Optional[int] = None
    expire_at: Optional[datetime] = None


class OrderCreate(BaseModel):
    schedule_id: int
    seat_ids: List[int]
    use_points: Optional[int] = 0


class OrderOut(BaseModel):
    id: int
    order_no: str
    user_id: int
    schedule_id: int
    seats_info: Optional[Any] = None
    total_amount: float
    discount_amount: float
    final_amount: float
    points_earned: int
    points_used: int
    status: OrderStatus
    locked_at: Optional[datetime]
    paid_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class ConcessionCreate(BaseModel):
    name: str
    category: Optional[str] = None
    price: float
    cost: Optional[float] = 0.0
    stock: int = 0
    safety_stock: int = 10
    image_url: Optional[str] = None


class ConcessionUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    price: Optional[float] = None
    cost: Optional[float] = None
    stock: Optional[int] = None
    safety_stock: Optional[int] = None
    is_active: Optional[bool] = None


class ConcessionOut(BaseModel):
    id: int
    name: str
    category: Optional[str]
    price: float
    cost: float
    stock: int
    safety_stock: int
    is_active: bool
    image_url: Optional[str]

    class Config:
        from_attributes = True


class RestockRequestCreate(BaseModel):
    concession_id: int
    quantity: int
    reason: Optional[str] = None


class RestockApproveRequest(BaseModel):
    approved: bool
    comment: Optional[str] = None


class RestockRequestOut(BaseModel):
    id: int
    concession_id: int
    quantity: int
    reason: Optional[str]
    status: RestockStatus
    requested_by: Optional[int]
    approved_by: Optional[int]
    approved_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class MemberOut(BaseModel):
    id: int
    user_id: int
    tier: MemberTier
    points: int
    total_spent: float
    created_at: datetime

    class Config:
        from_attributes = True


class PointRecordOut(BaseModel):
    id: int
    member_id: int
    points: int
    point_type: PointType
    description: Optional[str]
    order_id: Optional[int]
    created_at: datetime

    class Config:
        from_attributes = True


class RedeemRequest(BaseModel):
    item_type: str
    item_id: Optional[int] = None
    points: int


class ConcessionOrderCreate(BaseModel):
    items: List[dict]
    use_points: Optional[int] = 0


class ConcessionOrderOut(BaseModel):
    id: int
    user_id: int
    items: Any
    total_amount: float
    discount_amount: float
    final_amount: float
    points_earned: int
    points_used: int
    status: OrderStatus
    created_at: datetime

    class Config:
        from_attributes = True


class NotificationOut(BaseModel):
    id: int
    user_id: Optional[int]
    type: NotificationType
    title: str
    content: Optional[str]
    is_read: bool
    created_at: datetime

    class Config:
        from_attributes = True


class DailyReportOut(BaseModel):
    id: int
    report_date: str
    hall_id: Optional[int]
    total_showings: int
    total_attendance: int
    total_capacity: int
    attendance_rate: float
    ticket_revenue: float
    concession_revenue: float
    new_members: int
    concession_sales: Optional[Any] = None
    created_at: datetime

    class Config:
        from_attributes = True


class ReportQuery(BaseModel):
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    hall_id: Optional[int] = None


class ApiResponse(BaseModel):
    code: int = 0
    message: str = "success"
    data: Optional[Any] = None
