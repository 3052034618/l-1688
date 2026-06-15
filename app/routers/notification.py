from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import Notification, NotificationType, User, UserRole
from app.schemas.schemas import NotificationOut, ApiResponse
from app.utils.auth import get_current_user, require_admin, require_cashier

router = APIRouter(prefix="/api/notifications", tags=["通知管理"])


@router.get("", response_model=ApiResponse)
def list_notifications(
    type: Optional[NotificationType] = None,
    is_read: Optional[bool] = None,
    limit: int = Query(50, le=200),
    offset: int = 0,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Notification).filter(Notification.user_id == current_user.id)
    if type:
        query = query.filter(Notification.type == type)
    if is_read is not None:
        query = query.filter(Notification.is_read == is_read)
    total = query.count()
    items = query.order_by(Notification.created_at.desc()).offset(offset).limit(limit).all()
    return ApiResponse(data={"total": total, "items": [NotificationOut.model_validate(n).model_dump() for n in items]})


@router.put("/{notification_id}/read", response_model=ApiResponse)
def mark_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = db.query(Notification).filter(Notification.id == notification_id, Notification.user_id == current_user.id).first()
    if not notif:
        return ApiResponse(code=1, message="通知不存在")
    notif.is_read = True
    db.commit()
    return ApiResponse(data=NotificationOut.model_validate(notif).model_dump())


@router.put("/read-all", response_model=ApiResponse)
def mark_all_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(Notification).filter(Notification.user_id == current_user.id, Notification.is_read == False).update({"is_read": True})
    db.commit()
    return ApiResponse(message="全部标记已读")


@router.get("/unread-count", response_model=ApiResponse)
def unread_count(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    count = db.query(Notification).filter(Notification.user_id == current_user.id, Notification.is_read == False).count()
    return ApiResponse(data={"count": count})
