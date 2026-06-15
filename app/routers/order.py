from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import Order, OrderStatus, Member, SeatLock, Seat, Schedule, User, UserRole
from app.schemas.schemas import LockSeatsRequest, OrderCreate, OrderOut, ApiResponse
from app.services.seat_lock import lock_seats, get_seat_status_map
from app.services.membership import calculate_discount_and_points, update_member_after_purchase
from app.services.notification import notify_order_status
from app.utils.auth import require_admin, require_cashier, require_member, get_current_user

router = APIRouter(prefix="/api/orders", tags=["选座购票"])


@router.get("", response_model=ApiResponse)
def list_orders(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role in (UserRole.admin, UserRole.cashier):
        orders = db.query(Order).order_by(Order.created_at.desc()).all()
    else:
        orders = db.query(Order).filter(Order.user_id == current_user.id).order_by(Order.created_at.desc()).all()
    data = [OrderOut.model_validate(o).model_dump() for o in orders]
    return ApiResponse(data=data)


@router.get("/{order_id}", response_model=ApiResponse)
def get_order(order_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    if current_user.role == UserRole.member and order.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权查看此订单")
    data = OrderOut.model_validate(order).model_dump()
    return ApiResponse(data=data)


@router.post("/lock-seats", response_model=ApiResponse)
def lock_seats_endpoint(
    req: LockSeatsRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_member),
):
    try:
        result = lock_seats(db=db, schedule_id=req.schedule_id, seat_ids=req.seat_ids, user_id=current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not result.get("success"):
        return ApiResponse(code=1, message=result.get("message", "锁座失败"), data=result)
    return ApiResponse(data=result)


@router.post("/create", response_model=ApiResponse)
def create_order(
    req: OrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_member),
):
    try:
        lock_result = lock_seats(db=db, schedule_id=req.schedule_id, seat_ids=req.seat_ids, user_id=current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not lock_result.get("success"):
        return ApiResponse(code=1, message=lock_result.get("message", "锁座失败"), data=lock_result)

    schedule = db.query(Schedule).filter(Schedule.id == req.schedule_id).first()
    total_amount = schedule.price * len(req.seat_ids)

    member = db.query(Member).filter(Member.user_id == current_user.id).first()
    discount_info = calculate_discount_and_points(member, total_amount) if member else {
        "original_amount": total_amount,
        "discount_rate": 1.0,
        "discount_amount": 0.0,
        "final_amount": total_amount,
        "points_earned": 0,
        "points_rate": 1.0,
    }

    points_used = min(req.use_points or 0, member.points if member else 0)
    points_deduction = points_used * 0.01
    final_amount = max(round(discount_info["final_amount"] - points_deduction, 2), 0.0)

    order_no = f"ORD{datetime.utcnow().strftime('%Y%m%d%H%M%S')}{current_user.id}"

    seats_info = []
    for sid in req.seat_ids:
        seat = db.query(Seat).filter(Seat.id == sid).first()
        if seat:
            seats_info.append({"seat_id": seat.id, "row_label": seat.row_label, "col_num": seat.col_num, "seat_type": seat.seat_type})

    order = Order(
        order_no=order_no,
        user_id=current_user.id,
        schedule_id=req.schedule_id,
        seats_info=seats_info,
        total_amount=total_amount,
        discount_amount=discount_info["discount_amount"],
        final_amount=final_amount,
        points_earned=discount_info["points_earned"],
        points_used=points_used,
        status=OrderStatus.pending,
        locked_at=datetime.utcnow(),
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    lock_ids = lock_result.get("lock_ids", [])
    if lock_ids:
        db.query(SeatLock).filter(SeatLock.id.in_(lock_ids)).update({SeatLock.order_id: order.id}, synchronize_session="fetch")
        db.commit()

    data = OrderOut.model_validate(order).model_dump()
    return ApiResponse(data=data)


@router.post("/{order_id}/pay", response_model=ApiResponse)
def pay_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_member),
):
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    if order.user_id != current_user.id and current_user.role == UserRole.member:
        raise HTTPException(status_code=403, detail="无权操作此订单")
    if order.status != OrderStatus.pending:
        raise HTTPException(status_code=400, detail="订单状态不可支付")

    order.status = OrderStatus.paid
    order.paid_at = datetime.utcnow()
    order.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(order)

    member = db.query(Member).filter(Member.user_id == order.user_id).first()
    if member:
        update_member_after_purchase(
            db=db,
            member=member,
            final_amount=order.final_amount,
            earned_points=order.points_earned,
            order_id=order.id,
        )

    data = OrderOut.model_validate(order).model_dump()
    return ApiResponse(data=data)


@router.get("/schedules/{schedule_id}/seats", response_model=ApiResponse)
def get_seat_map(schedule_id: int, db: Session = Depends(get_db)):
    try:
        seat_map = get_seat_status_map(db=db, schedule_id=schedule_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return ApiResponse(data=seat_map)
