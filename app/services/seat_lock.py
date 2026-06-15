import asyncio
from datetime import datetime, timedelta
from typing import Dict, Set

from fastapi import WebSocket
from sqlalchemy.orm import Session

from app.config import SEAT_LOCK_MINUTES
from app.models.models import SeatLock, Schedule, Order, OrderStatus, Seat, Notification, NotificationType, ScheduleStatus
from app.utils.auth import decode_token

_ws_connections: Dict[int, Set[WebSocket]] = {}


def add_connection(user_id: int, ws: WebSocket):
    if user_id not in _ws_connections:
        _ws_connections[user_id] = set()
    _ws_connections[user_id].add(ws)


def remove_connection(user_id: int, ws: WebSocket):
    if user_id in _ws_connections:
        _ws_connections[user_id].discard(ws)
        if not _ws_connections[user_id]:
            del _ws_connections[user_id]


async def broadcast_to_role(db: Session, user_ids: list, message: dict):
    for uid in user_ids:
        if uid in _ws_connections:
            dead = set()
            for ws in _ws_connections[uid]:
                try:
                    await ws.send_json(message)
                except Exception:
                    dead.add(ws)
            _ws_connections[uid] -= dead


async def send_to_user(user_id: int, message: dict):
    if user_id in _ws_connections:
        dead = set()
        for ws in _ws_connections[user_id]:
            try:
                await ws.send_json(message)
            except Exception:
                dead.add(ws)
        _ws_connections[user_id] -= dead


def lock_seats(db: Session, schedule_id: int, seat_ids: list, user_id: int) -> dict:
    schedule = db.query(Schedule).filter(Schedule.id == schedule_id).first()
    if not schedule:
        raise ValueError("场次不存在")
    if schedule.status not in [ScheduleStatus.scheduled, ScheduleStatus.locked]:
        raise ValueError("该场次不可选座")

    now = datetime.utcnow()
    expire_at = now + timedelta(minutes=SEAT_LOCK_MINUTES)

    already_locked = (
        db.query(SeatLock)
        .filter(
            SeatLock.schedule_id == schedule_id,
            SeatLock.seat_id.in_(seat_ids),
            SeatLock.is_released == False,
            SeatLock.expire_at > now,
        )
        .all()
    )
    if already_locked:
        locked_ids = [l.seat_id for l in already_locked]
        return {"success": False, "message": f"座位已被锁定: {locked_ids}", "locked_seats": locked_ids}

    locks = []
    for sid in seat_ids:
        lock = SeatLock(
            schedule_id=schedule_id,
            seat_id=sid,
            user_id=user_id,
            locked_at=now,
            expire_at=expire_at,
        )
        db.add(lock)
        locks.append(lock)
    db.commit()

    return {
        "success": True,
        "message": f"已锁定{len(seat_ids)}个座位，请在{SEAT_LOCK_MINUTES}分钟内完成支付",
        "expire_at": expire_at.isoformat(),
        "lock_ids": [l.id for l in locks],
    }


def release_expired_locks(db: Session) -> list:
    now = datetime.utcnow()
    expired = db.query(SeatLock).filter(
        SeatLock.is_released == False,
        SeatLock.expire_at <= now,
    ).all()

    released_user_ids = set()
    for lock in expired:
        lock.is_released = True
        released_user_ids.add(lock.user_id)

        pending_order = (
            db.query(Order)
            .filter(
                Order.schedule_id == lock.schedule_id,
                Order.user_id == lock.user_id,
                Order.status == OrderStatus.pending,
            )
            .first()
        )
        if pending_order:
            pending_order.status = OrderStatus.timeout
            pending_order.updated_at = now

    if expired:
        db.commit()

    return list(released_user_ids)


def get_seat_status_map(db: Session, schedule_id: int) -> list:
    schedule = db.query(Schedule).filter(Schedule.id == schedule_id).first()
    if not schedule:
        raise ValueError("场次不存在")
    hall_id = schedule.hall_id
    seats = db.query(Seat).filter(Seat.hall_id == hall_id, Seat.is_active == True).all()

    now = datetime.utcnow()
    active_locks = (
        db.query(SeatLock)
        .filter(SeatLock.schedule_id == schedule_id, SeatLock.is_released == False, SeatLock.expire_at > now)
        .all()
    )
    lock_map = {l.seat_id: l for l in active_locks}

    paid_orders = (
        db.query(Order)
        .filter(Order.schedule_id == schedule_id, Order.status == OrderStatus.paid)
        .all()
    )
    sold_seat_ids = set()
    for order in paid_orders:
        if order.seats_info:
            for s in order.seats_info:
                if isinstance(s, dict):
                    sold_seat_ids.add(s.get("seat_id"))

    result = []
    for seat in seats:
        if seat.id in sold_seat_ids:
            status = "sold"
            locked_by = None
            expire = None
        elif seat.id in lock_map:
            status = "locked"
            locked_by = lock_map[seat.id].user_id
            expire = lock_map[seat.id].expire_at
        else:
            status = "available"
            locked_by = None
            expire = None

        result.append({
            "seat_id": seat.id,
            "row_label": seat.row_label,
            "col_num": seat.col_num,
            "seat_type": seat.seat_type,
            "status": status,
            "locked_by": locked_by,
            "expire_at": expire.isoformat() if expire else None,
        })
    return result


def create_notification(db: Session, user_id: int, ntype: NotificationType, title: str, content: str) -> Notification:
    notif = Notification(user_id=user_id, type=ntype, title=title, content=content)
    db.add(notif)
    db.commit()
    db.refresh(notif)
    return notif
