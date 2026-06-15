from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Optional

from app.database import get_db
from app.models.models import Concession, RestockRequest, RestockStatus, ConcessionOrder, OrderStatus, User
from app.schemas.schemas import (
    ConcessionCreate, ConcessionUpdate, ConcessionOut,
    RestockRequestCreate, RestockApproveRequest, RestockRequestOut,
    ConcessionOrderCreate, ConcessionOrderOut, ApiResponse,
)
from app.services.inventory import check_inventory_levels, approve_restock, deduct_concession_stock
from app.services.membership import calculate_discount_and_points, update_member_after_purchase
from app.utils.auth import require_admin, require_cashier, require_member, get_current_user
from app.models.models import Member

router = APIRouter(prefix="/api/concessions", tags=["卖品管理"])


@router.get("", response_model=ApiResponse)
def list_concessions(category: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(Concession).filter(Concession.is_active == True)
    if category:
        query = query.filter(Concession.category == category)
    items = query.all()
    return ApiResponse(data=[ConcessionOut.model_validate(i).model_dump() for i in items])


@router.get("/inventory/alerts", response_model=ApiResponse)
def check_inventory(current_user: User = Depends(require_cashier), db: Session = Depends(get_db)):
    results = check_inventory_levels(db)
    return ApiResponse(data=results)


@router.get("/{concession_id}", response_model=ApiResponse)
def get_concession(concession_id: int, db: Session = Depends(get_db)):
    item = db.query(Concession).filter(Concession.id == concession_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="卖品不存在")
    return ApiResponse(data=ConcessionOut.model_validate(item).model_dump())


@router.post("", response_model=ApiResponse)
def create_concession(req: ConcessionCreate, current_user: User = Depends(require_admin), db: Session = Depends(get_db)):
    item = Concession(
        name=req.name,
        category=req.category,
        price=req.price,
        cost=req.cost,
        stock=req.stock,
        safety_stock=req.safety_stock,
        image_url=req.image_url,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return ApiResponse(data=ConcessionOut.model_validate(item).model_dump())


@router.put("/{concession_id}", response_model=ApiResponse)
def update_concession(concession_id: int, req: ConcessionUpdate, current_user: User = Depends(require_admin), db: Session = Depends(get_db)):
    item = db.query(Concession).filter(Concession.id == concession_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="卖品不存在")
    update_data = req.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return ApiResponse(data=ConcessionOut.model_validate(item).model_dump())


@router.get("/restock-requests", response_model=ApiResponse)
def list_restock_requests(current_user: User = Depends(require_cashier), db: Session = Depends(get_db)):
    items = db.query(RestockRequest).order_by(RestockRequest.created_at.desc()).all()
    return ApiResponse(data=[RestockRequestOut.model_validate(i).model_dump() for i in items])


@router.post("/restock-requests", response_model=ApiResponse)
def create_restock_request(req: RestockRequestCreate, current_user: User = Depends(require_cashier), db: Session = Depends(get_db)):
    item = RestockRequest(
        concession_id=req.concession_id,
        quantity=req.quantity,
        reason=req.reason,
        requested_by=current_user.id,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return ApiResponse(data=RestockRequestOut.model_validate(item).model_dump())


@router.post("/restock-requests/{request_id}/approve", response_model=ApiResponse)
def approve_restock_request(request_id: int, req: RestockApproveRequest, current_user: User = Depends(require_admin), db: Session = Depends(get_db)):
    try:
        result = approve_restock(db, request_id, current_user.id, req.approved, req.comment)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ApiResponse(data=result)


@router.post("/concession-orders", response_model=ApiResponse)
def create_concession_order(req: ConcessionOrderCreate, current_user: User = Depends(require_member), db: Session = Depends(get_db)):
    member = db.query(Member).filter(Member.user_id == current_user.id).first()
    if not member:
        raise HTTPException(status_code=404, detail="会员信息不存在")

    total_amount = 0.0
    for item in req.items:
        concession = db.query(Concession).filter(Concession.id == item.get("concession_id"), Concession.is_active == True).first()
        if not concession:
            raise HTTPException(status_code=404, detail=f"卖品{item.get('concession_id')}不存在")
        total_amount += concession.price * item.get("quantity", 1)

    calc = calculate_discount_and_points(member, total_amount)
    discount_amount = calc["discount_amount"]
    final_amount = calc["final_amount"]
    points_earned = calc["points_earned"]
    points_used = req.use_points or 0

    if points_used > 0:
        if member.points < points_used:
            raise HTTPException(status_code=400, detail="积分不足")
        final_amount = max(0, final_amount - points_used)
        member.points -= points_used

    for item in req.items:
        try:
            deduct_concession_stock(db, item.get("concession_id"), item.get("quantity", 1))
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

    order = ConcessionOrder(
        user_id=current_user.id,
        items=req.items,
        total_amount=total_amount,
        discount_amount=discount_amount,
        final_amount=final_amount,
        points_earned=points_earned,
        points_used=points_used,
        status=OrderStatus.paid,
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    update_member_after_purchase(db, member, final_amount, points_earned, order_id=order.id)

    return ApiResponse(data=ConcessionOrderOut.model_validate(order).model_dump())
