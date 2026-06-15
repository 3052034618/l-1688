import json
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.models.models import (
    Notification, NotificationType, User, UserRole,
    Schedule, ScheduleStatus, Order, OrderStatus,
)
from app.services.seat_lock import send_to_user, _ws_connections


async def notify_schedule_change(db: Session, schedule_id: int, change_type: str, detail: str = ""):
    schedule = db.query(Schedule).filter(Schedule.id == schedule_id).first()
    if not schedule:
        return
    title_map = {
        "updated": "场次变更通知",
        "cancelled": "场次取消通知",
        "added": "新场次通知",
    }
    title = title_map.get(change_type, "场次通知")
    content = f"影片【{schedule.movie.title if schedule.movie else ''}】{detail or change_type}"

    staff_ids = [u.id for u in db.query(User).filter(User.role.in_([UserRole.admin, UserRole.cashier]), User.is_active == True).all()]
    paid_orders = db.query(Order).filter(Order.schedule_id == schedule_id, Order.status == OrderStatus.paid).all()
    member_ids = [o.user_id for o in paid_orders]

    all_ids = list(set(staff_ids + member_ids))
    for uid in all_ids:
        notif = Notification(
            user_id=uid,
            type=NotificationType.schedule_change,
            title=title,
            content=content,
        )
        db.add(notif)

    db.commit()

    message = {"type": "schedule_change", "title": title, "content": content, "schedule_id": schedule_id}
    for uid in all_ids:
        await send_to_user(uid, message)


async def notify_order_status(db: Session, user_id: int, order_no: str, status: str, detail: str = ""):
    title = "订单状态更新"
    content = f"订单{order_no}状态变更为{status}"
    if detail:
        content += f"，{detail}"

    notif = Notification(
        user_id=user_id,
        type=NotificationType.order_status,
        title=title,
        content=content,
    )
    db.add(notif)
    db.commit()

    await send_to_user(user_id, {"type": "order_status", "title": title, "content": content, "order_no": order_no})


async def notify_inventory_alert(db: Session, concession_name: str, stock: int, safety_stock: int):
    staff = db.query(User).filter(User.role.in_([UserRole.admin, UserRole.cashier]), User.is_active == True).all()
    content = f"卖品【{concession_name}】库存({stock})低于安全水位({safety_stock})"
    for s in staff:
        notif = Notification(
            user_id=s.id,
            type=NotificationType.inventory_alert,
            title="库存预警",
            content=content,
        )
        db.add(notif)
    db.commit()

    message = {"type": "inventory_alert", "title": "库存预警", "content": content}
    for s in staff:
        await send_to_user(s.id, message)


async def notify_seat_release(db: Session, user_id: int, detail: str):
    notif = Notification(
        user_id=user_id,
        type=NotificationType.seat_release,
        title="座位已释放",
        content=detail,
    )
    db.add(notif)
    db.commit()

    await send_to_user(user_id, {"type": "seat_release", "title": "座位已释放", "content": detail})
