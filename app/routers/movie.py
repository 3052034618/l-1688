from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import Movie, UserRole
from app.schemas.schemas import MovieCreate, MovieUpdate, MovieOut, ApiResponse
from app.utils.auth import require_admin

router = APIRouter(prefix="/api/movies", tags=["影片管理"])


@router.get("", response_model=ApiResponse)
def list_movies(status: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(Movie)
    if status:
        query = query.filter(Movie.status == status)
    movies = query.all()
    return ApiResponse(data=[MovieOut.model_validate(m).model_dump() for m in movies])


@router.get("/{movie_id}", response_model=ApiResponse)
def get_movie(movie_id: int, db: Session = Depends(get_db)):
    movie = db.query(Movie).filter(Movie.id == movie_id).first()
    if not movie:
        raise HTTPException(status_code=404, detail="影片不存在")
    return ApiResponse(data=MovieOut.model_validate(movie).model_dump())


@router.post("", response_model=ApiResponse)
def create_movie(req: MovieCreate, db: Session = Depends(get_db), _=Depends(require_admin)):
    movie = Movie(**req.model_dump())
    db.add(movie)
    db.commit()
    db.refresh(movie)
    return ApiResponse(data=MovieOut.model_validate(movie).model_dump())


@router.put("/{movie_id}", response_model=ApiResponse)
def update_movie(movie_id: int, req: MovieUpdate, db: Session = Depends(get_db), _=Depends(require_admin)):
    movie = db.query(Movie).filter(Movie.id == movie_id).first()
    if not movie:
        raise HTTPException(status_code=404, detail="影片不存在")
    update_data = req.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(movie, key, value)
    db.commit()
    db.refresh(movie)
    return ApiResponse(data=MovieOut.model_validate(movie).model_dump())


@router.delete("/{movie_id}", response_model=ApiResponse)
def delete_movie(movie_id: int, db: Session = Depends(get_db), _=Depends(require_admin)):
    movie = db.query(Movie).filter(Movie.id == movie_id).first()
    if not movie:
        raise HTTPException(status_code=404, detail="影片不存在")
    movie.status = "inactive"
    db.commit()
    db.refresh(movie)
    return ApiResponse(data=MovieOut.model_validate(movie).model_dump())
