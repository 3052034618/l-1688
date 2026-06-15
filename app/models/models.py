import enum
from datetime import datetime

from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, Enum, Text, ForeignKey, JSON
from sqlalchemy.orm import relationship

from app.database import Base


class UserRole(str, enum.Enum):
    admin = "admin"
    cashier = "cashier"
    member = "member"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    hashed_password = Column(String(128), nullable=False)
    role = Column(Enum(UserRole), default=UserRole.member, nullable=False)
    phone = Column(String(20), unique=True, index=True, nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    member_profile = relationship("Member", back_populates="user", uselist=False)


class Movie(Base):
    __tablename__ = "movies"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(100), nullable=False)
    duration = Column(Integer, nullable=False)
    genre = Column(String(50))
    director = Column(String(50))
    rating = Column(Float, default=0.0)
    status = Column(String(20), default="active")
    description = Column(Text)
    poster_url = Column(String(255))
    created_at = Column(DateTime, default=datetime.utcnow)

    schedules = relationship("Schedule", back_populates="movie")


class Hall(Base):
    __tablename__ = "halls"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), nullable=False)
    capacity = Column(Integer, nullable=False)
    hall_type = Column(String(30))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    seats = relationship("Seat", back_populates="hall", cascade="all, delete-orphan")
    schedules = relationship("Schedule", back_populates="hall")


class Seat(Base):
    __tablename__ = "seats"

    id = Column(Integer, primary_key=True, index=True)
    hall_id = Column(Integer, ForeignKey("halls.id"), nullable=False)
    row_label = Column(String(5), nullable=False)
    col_num = Column(Integer, nullable=False)
    seat_type = Column(String(20), default="normal")
    is_active = Column(Boolean, default=True)

    hall = relationship("Hall", back_populates="seats")


class ScheduleStatus(str, enum.Enum):
    scheduled = "scheduled"
    locked = "locked"
    showing = "showing"
    completed = "completed"
    cancelled = "cancelled"


class Schedule(Base):
    __tablename__ = "schedules"

    id = Column(Integer, primary_key=True, index=True)
    movie_id = Column(Integer, ForeignKey("movies.id"), nullable=False)
    hall_id = Column(Integer, ForeignKey("halls.id"), nullable=False)
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=False)
    price = Column(Float, nullable=False)
    status = Column(Enum(ScheduleStatus), default=ScheduleStatus.scheduled)
    attendance_rate = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    movie = relationship("Movie", back_populates="schedules")
    hall = relationship("Hall", back_populates="schedules")
    orders = relationship("Order", back_populates="schedule")


class OrderStatus(str, enum.Enum):
    pending = "pending"
    paid = "paid"
    cancelled = "cancelled"
    refunded = "refunded"
    timeout = "timeout"


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    order_no = Column(String(32), unique=True, index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    schedule_id = Column(Integer, ForeignKey("schedules.id"), nullable=False)
    seats_info = Column(JSON)
    total_amount = Column(Float, nullable=False)
    discount_amount = Column(Float, default=0.0)
    final_amount = Column(Float, nullable=False)
    points_earned = Column(Integer, default=0)
    points_used = Column(Integer, default=0)
    status = Column(Enum(OrderStatus), default=OrderStatus.pending)
    locked_at = Column(DateTime)
    paid_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    schedule = relationship("Schedule", back_populates="orders")
    user = relationship("User")


class SeatLock(Base):
    __tablename__ = "seat_locks"

    id = Column(Integer, primary_key=True, index=True)
    schedule_id = Column(Integer, ForeignKey("schedules.id"), nullable=False)
    seat_id = Column(Integer, ForeignKey("seats.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=True)
    locked_at = Column(DateTime, default=datetime.utcnow)
    expire_at = Column(DateTime, nullable=False)
    is_released = Column(Boolean, default=False)


class Concession(Base):
    __tablename__ = "concessions"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    category = Column(String(50))
    price = Column(Float, nullable=False)
    cost = Column(Float, default=0.0)
    stock = Column(Integer, default=0)
    safety_stock = Column(Integer, default=10)
    is_active = Column(Boolean, default=True)
    image_url = Column(String(255))
    created_at = Column(DateTime, default=datetime.utcnow)


class RestockStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    completed = "completed"


class RestockRequest(Base):
    __tablename__ = "restock_requests"

    id = Column(Integer, primary_key=True, index=True)
    concession_id = Column(Integer, ForeignKey("concessions.id"), nullable=False)
    quantity = Column(Integer, nullable=False)
    reason = Column(String(255))
    status = Column(Enum(RestockStatus), default=RestockStatus.pending)
    requested_by = Column(Integer, ForeignKey("users.id"))
    approved_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    concession = relationship("Concession")
    requester = relationship("User", foreign_keys=[requested_by])
    approver = relationship("User", foreign_keys=[approved_by])


class MemberTier(str, enum.Enum):
    normal = "normal"
    silver = "silver"
    gold = "gold"
    platinum = "platinum"


class Member(Base):
    __tablename__ = "members"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    tier = Column(Enum(MemberTier), default=MemberTier.normal)
    points = Column(Integer, default=0)
    total_spent = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="member_profile")
    point_records = relationship("PointRecord", back_populates="member")


class PointType(str, enum.Enum):
    earn = "earn"
    redeem = "redeem"
    expire = "expire"


class PointRecord(Base):
    __tablename__ = "point_records"

    id = Column(Integer, primary_key=True, index=True)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False)
    points = Column(Integer, nullable=False)
    point_type = Column(Enum(PointType), nullable=False)
    description = Column(String(255))
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    member = relationship("Member", back_populates="point_records")


class ConcessionOrder(Base):
    __tablename__ = "concession_orders"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    items = Column(JSON, nullable=False)
    total_amount = Column(Float, nullable=False)
    discount_amount = Column(Float, default=0.0)
    final_amount = Column(Float, nullable=False)
    points_earned = Column(Integer, default=0)
    points_used = Column(Integer, default=0)
    status = Column(Enum(OrderStatus), default=OrderStatus.pending)
    created_at = Column(DateTime, default=datetime.utcnow)


class NotificationType(str, enum.Enum):
    schedule_change = "schedule_change"
    order_status = "order_status"
    inventory_alert = "inventory_alert"
    seat_release = "seat_release"
    restock_approval = "restock_approval"
    member_upgrade = "member_upgrade"
    report_ready = "report_ready"


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    type = Column(Enum(NotificationType), nullable=False)
    title = Column(String(100), nullable=False)
    content = Column(Text)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class DailyReport(Base):
    __tablename__ = "daily_reports"

    id = Column(Integer, primary_key=True, index=True)
    report_date = Column(String(10), nullable=False)
    hall_id = Column(Integer, ForeignKey("halls.id"), nullable=True)
    total_showings = Column(Integer, default=0)
    total_attendance = Column(Integer, default=0)
    total_capacity = Column(Integer, default=0)
    attendance_rate = Column(Float, default=0.0)
    ticket_revenue = Column(Float, default=0.0)
    concession_revenue = Column(Float, default=0.0)
    new_members = Column(Integer, default=0)
    concession_sales = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)
