from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.config import MEMBER_TIERS
from app.models.models import Member, MemberTier, PointRecord, User
from app.schemas.schemas import MemberOut, PointRecordOut, RedeemRequest, ApiResponse
from app.services.membership import redeem_points
from app.utils.auth import require_admin, get_current_user

router = APIRouter(prefix="/api/members", tags=["会员管理"])


@router.get("/profile", response_model=ApiResponse)
def get_member_profile(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    member = db.query(Member).filter(Member.user_id == current_user.id).first()
    if not member:
        raise HTTPException(status_code=404, detail="会员信息不存在")
    return ApiResponse(data=MemberOut.model_validate(member).model_dump())


@router.get("/points", response_model=ApiResponse)
def get_point_records(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    member = db.query(Member).filter(Member.user_id == current_user.id).first()
    if not member:
        raise HTTPException(status_code=404, detail="会员信息不存在")
    records = db.query(PointRecord).filter(PointRecord.member_id == member.id).order_by(PointRecord.created_at.desc()).all()
    return ApiResponse(data=[PointRecordOut.model_validate(r).model_dump() for r in records])


@router.post("/redeem", response_model=ApiResponse)
def redeem_member_points(req: RedeemRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    member = db.query(Member).filter(Member.user_id == current_user.id).first()
    if not member:
        raise HTTPException(status_code=404, detail="会员信息不存在")
    try:
        result = redeem_points(db, member, req.item_type, req.item_id, req.points)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ApiResponse(data=result)


@router.get("/tiers", response_model=ApiResponse)
def get_tier_info():
    return ApiResponse(data=MEMBER_TIERS)


@router.get("", response_model=ApiResponse)
def list_members(current_user: User = Depends(require_admin), db: Session = Depends(get_db)):
    members = db.query(Member).all()
    return ApiResponse(data=[MemberOut.model_validate(m).model_dump() for m in members])
