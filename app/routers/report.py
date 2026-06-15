from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import DailyReport, User
from app.schemas.schemas import DailyReportOut, ReportQuery, ApiResponse
from app.services.report_gen import generate_daily_report, generate_hall_reports, export_reports_excel
from app.utils.auth import require_admin, require_cashier

router = APIRouter(prefix="/api/reports", tags=["运营报表"])


@router.get("", response_model=ApiResponse)
def list_reports(
    start_date: str = Query(None),
    end_date: str = Query(None),
    hall_id: int = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_cashier),
):
    query = db.query(DailyReport)
    if start_date:
        query = query.filter(DailyReport.report_date >= start_date)
    if end_date:
        query = query.filter(DailyReport.report_date <= end_date)
    if hall_id:
        query = query.filter(DailyReport.hall_id == hall_id)
    reports = query.order_by(DailyReport.report_date.desc()).all()
    return ApiResponse(data=[DailyReportOut.model_validate(r).model_dump() for r in reports])


@router.post("/generate", response_model=ApiResponse)
def generate_report(
    date: str = Query(None, description="报表日期，默认昨天"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    main_report = generate_daily_report(db, date)
    hall_reports = generate_hall_reports(db, date)
    return ApiResponse(data={
        "main_report": DailyReportOut.model_validate(main_report).model_dump(),
        "hall_reports": [DailyReportOut.model_validate(r).model_dump() for r in hall_reports],
    })


@router.get("/export")
def export_report(
    start_date: str = Query(...),
    end_date: str = Query(...),
    hall_id: int = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_cashier),
):
    excel_data = export_reports_excel(db, start_date, end_date, hall_id)
    from io import BytesIO

    headers = {
        "Content-Disposition": f"attachment; filename=report_{start_date}_{end_date}.xlsx",
        "Content-Type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }
    return StreamingResponse(BytesIO(excel_data), headers=headers)
