from datetime import datetime, timedelta
from typing import List, Optional

from sqlalchemy.orm import Session

from app.models.models import Schedule, Movie, Hall, ScheduleStatus
from app.schemas.schemas import RecommendedSlot, ScheduleRecommendResponse


def check_schedule_conflict(
    db: Session, hall_id: int, start_time: datetime, end_time: datetime, exclude_id: Optional[int] = None
) -> Optional[Schedule]:
    query = db.query(Schedule).filter(
        Schedule.hall_id == hall_id,
        Schedule.status.in_([ScheduleStatus.scheduled, ScheduleStatus.locked, ScheduleStatus.showing]),
        Schedule.start_time < end_time,
        Schedule.end_time > start_time,
    )
    if exclude_id:
        query = query.filter(Schedule.id != exclude_id)
    return query.first()


def get_historical_attendance(db: Session, movie_id: int, hall_id: Optional[int] = None) -> float:
    query = db.query(Schedule).filter(
        Schedule.movie_id == movie_id,
        Schedule.status == ScheduleStatus.completed,
    )
    if hall_id:
        query = query.filter(Schedule.hall_id == hall_id)
    schedules = query.all()
    if not schedules:
        return 0.5
    return sum(s.attendance_rate for s in schedules) / len(schedules)


def calculate_slot_score(
    start_hour: int, attendance_rate: float, hall_capacity: int, is_peak: bool
) -> float:
    score = 0.0
    if is_peak:
        score += 30.0
    else:
        score += 10.0
    score += attendance_rate * 40.0
    score += min(hall_capacity / 10.0, 20.0)
    if 14 <= start_hour <= 21:
        score += 15.0
    elif 10 <= start_hour <= 13:
        score += 10.0
    else:
        score += 5.0
    return round(score, 2)


def is_peak_hour(dt: datetime) -> bool:
    hour = dt.hour
    weekday = dt.weekday()
    if weekday >= 5:
        return 10 <= hour <= 22
    return (11 <= hour <= 14) or (17 <= hour <= 22)


def recommend_schedule_slots(
    db: Session, movie_id: int, date_str: str, hall_id: Optional[int] = None
) -> ScheduleRecommendResponse:
    movie = db.query(Movie).filter(Movie.id == movie_id).first()
    if not movie:
        raise ValueError("影片不存在")
    target_date = datetime.strptime(date_str, "%Y-%m-%d")
    cleanup_min = 15
    total_duration = movie.duration + cleanup_min

    halls = db.query(Hall).filter(Hall.is_active == True)
    if hall_id:
        halls = halls.filter(Hall.id == hall_id)
    halls = halls.all()

    recommended = []
    alternative = []

    for hall in halls:
        historical_att = get_historical_attendance(db, movie_id, hall.id)
        for hour in range(8, 24):
            for minute_offset in [0, 30]:
                start = target_date.replace(hour=hour, minute=minute_offset, second=0, microsecond=0)
                end = start + timedelta(minutes=total_duration)
                if end.hour > 24 or (end.hour == 24 and end.minute > 0):
                    if end.day > target_date.day:
                        continue

                conflict = check_schedule_conflict(db, hall.id, start, end)
                slot = RecommendedSlot(
                    hall_id=hall.id,
                    hall_name=hall.name,
                    start_time=start,
                    end_time=end,
                    score=0.0,
                    reason="",
                )
                if conflict:
                    slot.score = calculate_slot_score(hour, historical_att, hall.capacity, is_peak_hour(start))
                    slot.reason = f"与场次#{conflict.id}冲突"
                    alternative.append(slot)
                else:
                    slot.score = calculate_slot_score(hour, historical_att, hall.capacity, is_peak_hour(start))
                    peak = "黄金时段" if is_peak_hour(start) else "非高峰时段"
                    slot.reason = f"{peak}，历史上座率{historical_att:.0%}，{hall.name}容量{hall.capacity}人"
                    recommended.append(slot)

    recommended.sort(key=lambda x: x.score, reverse=True)
    alternative.sort(key=lambda x: x.score, reverse=True)

    return ScheduleRecommendResponse(
        movie_title=movie.title,
        movie_duration=movie.duration,
        recommended_slots=recommended[:5],
        alternative_slots=alternative[:3] if alternative else None,
    )


def create_schedule_with_conflict_check(
    db: Session, movie_id: int, hall_id: int, start_time: datetime, price: float, auto_lock: bool = True
) -> dict:
    movie = db.query(Movie).filter(Movie.id == movie_id).first()
    if not movie:
        raise ValueError("影片不存在")
    hall = db.query(Hall).filter(Hall.id == hall_id, Hall.is_active == True).first()
    if not hall:
        raise ValueError("影厅不存在或已停用")

    cleanup_min = 15
    end_time = start_time + timedelta(minutes=movie.duration + cleanup_min)

    conflict = check_schedule_conflict(db, hall_id, start_time, end_time)
    if conflict:
        alt_slots = recommend_schedule_slots(db, movie_id, start_time.strftime("%Y-%m-%d"), hall_id)
        return {
            "success": False,
            "conflict_with": conflict.id,
            "message": f"与场次#{conflict.id}时间冲突",
            "alternative_slots": [s.model_dump() for s in (alt_slots.recommended_slots or [])[:3]],
        }

    schedule = Schedule(
        movie_id=movie_id,
        hall_id=hall_id,
        start_time=start_time,
        end_time=end_time,
        price=price,
        status=ScheduleStatus.locked if auto_lock else ScheduleStatus.scheduled,
    )
    db.add(schedule)
    db.commit()
    db.refresh(schedule)

    return {
        "success": True,
        "schedule_id": schedule.id,
        "message": "排片成功，场次已锁定" if auto_lock else "排片成功",
    }
