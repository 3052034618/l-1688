from typing import List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import Hall, Seat
from app.schemas.schemas import HallCreate, HallOut, SeatOut, ApiResponse
from app.utils.auth import require_admin

router = APIRouter(prefix="/api/halls", tags=["影厅管理"])


class SeatBatchCreate(BaseModel):
    seats: List[dict]


@router.get("", response_model=ApiResponse)
def list_halls(db: Session = Depends(get_db)):
    halls = db.query(Hall).all()
    return ApiResponse(data=[HallOut.model_validate(h).model_dump() for h in halls])


@router.get("/{hall_id}", response_model=ApiResponse)
def get_hall(hall_id: int, db: Session = Depends(get_db)):
    hall = db.query(Hall).filter(Hall.id == hall_id).first()
    if not hall:
        raise HTTPException(status_code=404, detail="影厅不存在")
    return ApiResponse(data=HallOut.model_validate(hall).model_dump())


@router.post("", response_model=ApiResponse)
def create_hall(req: HallCreate, db: Session = Depends(get_db), _=Depends(require_admin)):
    hall = Hall(**req.model_dump())
    db.add(hall)
    db.commit()
    db.refresh(hall)
    return ApiResponse(data=HallOut.model_validate(hall).model_dump())


@router.post("/{hall_id}/seats", response_model=ApiResponse)
def batch_create_seats(hall_id: int, req: SeatBatchCreate, db: Session = Depends(get_db), _=Depends(require_admin)):
    hall = db.query(Hall).filter(Hall.id == hall_id).first()
    if not hall:
        raise HTTPException(status_code=404, detail="影厅不存在")
    seats = []
    for seat_data in req.seats:
        seat = Seat(hall_id=hall_id, **seat_data)
        db.add(seat)
        seats.append(seat)
    db.commit()
    for s in seats:
        db.refresh(s)
    return ApiResponse(data=[SeatOut.model_validate(s).model_dump() for s in seats])


@router.get("/{hall_id}/seats", response_model=ApiResponse)
def list_seats(hall_id: int, db: Session = Depends(get_db)):
    hall = db.query(Hall).filter(Hall.id == hall_id).first()
    if not hall:
        raise HTTPException(status_code=404, detail="影厅不存在")
    seats = db.query(Seat).filter(Seat.hall_id == hall_id).all()
    return ApiResponse(data=[SeatOut.model_validate(s).model_dump() for s in seats])
