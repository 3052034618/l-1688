from datetime import datetime

from sqlalchemy.orm import Session

from app.config import INVENTORY_SAFETY_RATIO
from app.models.models import Concession, RestockRequest, RestockStatus, Notification, NotificationType, User, UserRole
from app.services.seat_lock import create_notification


def check_inventory_levels(db: Session) -> list:
    low_stock = db.query(Concession).filter(
        Concession.is_active == True,
        Concession.stock <= Concession.safety_stock,
    ).all()

    results = []
    for item in low_stock:
        suggested_qty = max(item.safety_stock * 3, 50)
        existing_pending = db.query(RestockRequest).filter(
            RestockRequest.concession_id == item.id,
            RestockRequest.status.in_([RestockStatus.pending, RestockStatus.approved]),
        ).first()

        if not existing_pending:
            req = RestockRequest(
                concession_id=item.id,
                quantity=suggested_qty,
                reason=f"库存({item.stock})低于安全水位({item.safety_stock})，自动生成补货申请",
            )
            db.add(req)
            db.commit()
            db.refresh(req)

            admins = db.query(User).filter(User.role.in_([UserRole.admin, UserRole.cashier]), User.is_active == True).all()
            for admin in admins:
                create_notification(
                    db, admin.id, NotificationType.inventory_alert,
                    "库存预警",
                    f"卖品【{item.name}】库存({item.stock})低于安全水位({item.safety_stock})，已生成补货申请#{req.id}",
                )
            results.append({"concession_id": item.id, "name": item.name, "stock": item.stock, "request_id": req.id})
        else:
            results.append({"concession_id": item.id, "name": item.name, "stock": item.stock, "request_id": existing_pending.id, "status": "already_pending"})

    return results


def approve_restock(db: Session, request_id: int, approver_id: int, approved: bool, comment: str = None) -> dict:
    req = db.query(RestockRequest).filter(RestockRequest.id == request_id).first()
    if not req:
        raise ValueError("补货申请不存在")
    if req.status != RestockStatus.pending:
        raise ValueError(f"申请状态为{req.status.value}，无法审批")

    if approved:
        req.status = RestockStatus.approved
        req.approved_by = approver_id
        req.approved_at = datetime.utcnow()
        concession = db.query(Concession).filter(Concession.id == req.concession_id).first()
        concession.stock += req.quantity
        req.status = RestockStatus.completed
        create_notification(
            db, req.requested_by or 0, NotificationType.restock_approval,
            "补货申请已通过",
            f"卖品【{concession.name}】补货{req.quantity}件已审批通过并入库",
        )
    else:
        req.status = RestockStatus.rejected
        req.approved_by = approver_id
        req.approved_at = datetime.utcnow()
        concession = db.query(Concession).filter(Concession.id == req.concession_id).first()
        create_notification(
            db, req.requested_by or 0, NotificationType.restock_approval,
            "补货申请已拒绝",
            f"卖品【{concession.name}】补货申请被拒绝" + (f"，原因: {comment}" if comment else ""),
        )

    db.commit()
    return {"success": True, "request_id": req.id, "status": req.status.value}


def deduct_concession_stock(db: Session, concession_id: int, quantity: int) -> bool:
    item = db.query(Concession).filter(Concession.id == concession_id, Concession.is_active == True).first()
    if not item:
        raise ValueError("卖品不存在")
    if item.stock < quantity:
        raise ValueError(f"库存不足，当前库存{item.stock}")
    item.stock -= quantity
    db.commit()
    if item.stock <= item.safety_stock:
        check_inventory_levels(db)
    return True
