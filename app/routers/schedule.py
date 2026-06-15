from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import Schedule, ScheduleStatus, Movie, Hall
from app.schemas.schemas import (
    ScheduleCreate,
    ScheduleRecommendRequest,
    ScheduleRecommendResponse,
    ScheduleOut,
    ScheduleDetailOut,
    ApiResponse,
)
from app.services.scheduler import create_schedule_with_conflict_check, recommend_schedule_slots
from app.utils.auth import require_admin, require_cashier, get_current_user

router = APIRouter(prefix="/api/schedules", tags=["排片管理"])


@router.get("", response_model=ApiResponse)
def list_schedules(
    movie_id: Optional[int] = Query(None),
    hall_id: Optional[int] = Query(None),
    date: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    query = db.query(Schedule)
    if movie_id:
        query = query.filter(Schedule.movie_id == movie_id)
    if hall_id:
        query = query.filter(Schedule.hall_id == hall_id)
    if date:
        target = datetime.strptime(date, "%Y-%m-%d")
        next_day = target.replace(hour=23, minute=59, second=59)
        query = query.filter(Schedule.start_time >= target, Schedule.start_time <= next_day)
    schedules = query.order_by(Schedule.start_time).all()
    data = [ScheduleOut.model_validate(s).model_dump() for s in schedules]
    return ApiResponse(data=data)


@router.get("/{schedule_id}", response_model=ApiResponse)
def get_schedule(schedule_id: int, db: Session = Depends(get_db)):
    schedule = db.query(Schedule).filter(Schedule.id == schedule_id).first()
    if not schedule:
        raise HTTPException(status_code=404, detail="场次不存在")
    data = ScheduleDetailOut.model_validate(schedule).model_dump()
    return ApiResponse(data=data)


@router.post("", response_model=ApiResponse)
def create_schedule(
    req: ScheduleCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_cashier),
):
    try:
        result = create_schedule_with_conflict_check(
            db=db,
            movie_id=req.movie_id,
            hall_id=req.hall_id,
            start_time=req.start_time,
            price=req.price,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not result.get("success"):
        return ApiResponse(code=1, message=result.get("message", "排片冲突"), data=result)
    return ApiResponse(data=result)


@router.post("/recommend", response_model=ApiResponse)
def recommend_slots(
    req: ScheduleRecommendRequest,
    db: Session = Depends(get_db),
    current_user=Depends(require_cashier),
):
    try:
        result = recommend_schedule_slots(
            db=db,
            movie_id=req.movie_id,
            date_str=req.date,
            hall_id=req.hall_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ApiResponse(data=result.model_dump())


@router.put("/{schedule_id}/status", response_model=ApiResponse)
def update_schedule_status(
    schedule_id: int,
    status: ScheduleStatus,
    db: Session = Depends(get_db),
    current_user=Depends(require_cashier),
):
    schedule = db.query(Schedule).filter(Schedule.id == schedule_id).first()
    if not schedule:
        raise HTTPException(status_code=404, detail="场次不存在")
    schedule.status = status
    schedule.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(schedule)
    data = ScheduleOut.model_validate(schedule).model_dump()
    return ApiResponse(data=data)


@router.delete("/{schedule_id}", response_model=ApiResponse)
def cancel_schedule(
    schedule_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_admin),
):
    schedule = db.query(Schedule).filter(Schedule.id == schedule_id).first()
    if not schedule:
        raise HTTPException(status_code=404, detail="场次不存在")
    schedule.status = ScheduleStatus.cancelled
    schedule.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(schedule)
    data = ScheduleOut.model_validate(schedule).model_dump()
    return ApiResponse(data=data)
