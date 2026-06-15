import io
from datetime import datetime, timedelta

from openpyxl import Workbook
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.models import (
    Schedule, Order, OrderStatus, Hall, ConcessionOrder,
    Member, DailyReport, Concession,
)


def generate_daily_report(db: Session, date_str: str = None) -> DailyReport:
    if not date_str:
        date_str = (datetime.utcnow() - timedelta(days=1)).strftime("%Y-%m-%d")

    target_date = datetime.strptime(date_str, "%Y-%m-%d")
    next_date = target_date + timedelta(days=1)

    halls = db.query(Hall).filter(Hall.is_active == True).all()
    total_showings = 0
    total_attendance = 0
    total_capacity = 0
    total_ticket_revenue = 0.0

    for hall in halls:
        schedules = db.query(Schedule).filter(
            Schedule.hall_id == hall.id,
            Schedule.start_time >= target_date,
            Schedule.start_time < next_date,
        ).all()
        for s in schedules:
            total_showings += 1
            total_capacity += s.hall.capacity if s.hall else 0
            paid_orders = db.query(Order).filter(
                Order.schedule_id == s.id,
                Order.status == OrderStatus.paid,
                Order.paid_at >= target_date,
                Order.paid_at < next_date,
            ).all()
            seat_count = 0
            for o in paid_orders:
                total_ticket_revenue += o.final_amount
                if o.seats_info:
                    seat_count += len(o.seats_info)
            total_attendance += seat_count

    attendance_rate = round(total_attendance / total_capacity, 4) if total_capacity > 0 else 0.0

    concession_orders = db.query(ConcessionOrder).filter(
        ConcessionOrder.status == OrderStatus.paid,
        ConcessionOrder.created_at >= target_date,
        ConcessionOrder.created_at < next_date,
    ).all()
    total_concession_revenue = sum(co.final_amount for co in concession_orders)

    concession_sales_map = {}
    for co in concession_orders:
        if co.items:
            for item in co.items:
                name = item.get("name", "未知")
                qty = item.get("quantity", 0)
                concession_sales_map[name] = concession_sales_map.get(name, 0) + qty

    new_members = db.query(Member).filter(
        Member.created_at >= target_date,
        Member.created_at < next_date,
    ).count()

    report = DailyReport(
        report_date=date_str,
        total_showings=total_showings,
        total_attendance=total_attendance,
        total_capacity=total_capacity,
        attendance_rate=attendance_rate,
        ticket_revenue=round(total_ticket_revenue, 2),
        concession_revenue=round(total_concession_revenue, 2),
        new_members=new_members,
        concession_sales=concession_sales_map,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


def generate_hall_reports(db: Session, date_str: str = None) -> list:
    if not date_str:
        date_str = (datetime.utcnow() - timedelta(days=1)).strftime("%Y-%m-%d")

    target_date = datetime.strptime(date_str, "%Y-%m-%d")
    next_date = target_date + timedelta(days=1)

    halls = db.query(Hall).filter(Hall.is_active == True).all()
    reports = []
    for hall in halls:
        existing = db.query(DailyReport).filter(
            DailyReport.report_date == date_str,
            DailyReport.hall_id == hall.id,
        ).first()
        if existing:
            reports.append(existing)
            continue

        schedules = db.query(Schedule).filter(
            Schedule.hall_id == hall.id,
            Schedule.start_time >= target_date,
            Schedule.start_time < next_date,
        ).all()
        total_showings = len(schedules)
        total_capacity = hall.capacity * total_showings
        total_attendance = 0
        ticket_revenue = 0.0

        for s in schedules:
            paid_orders = db.query(Order).filter(
                Order.schedule_id == s.id,
                Order.status == OrderStatus.paid,
            ).all()
            for o in paid_orders:
                ticket_revenue += o.final_amount
                if o.seats_info:
                    total_attendance += len(o.seats_info)

        attendance_rate = round(total_attendance / total_capacity, 4) if total_capacity > 0 else 0.0

        report = DailyReport(
            report_date=date_str,
            hall_id=hall.id,
            total_showings=total_showings,
            total_attendance=total_attendance,
            total_capacity=total_capacity,
            attendance_rate=attendance_rate,
            ticket_revenue=round(ticket_revenue, 2),
        )
        db.add(report)
        db.commit()
        db.refresh(report)
        reports.append(report)

    return reports


def export_reports_excel(db: Session, start_date: str, end_date: str, hall_id: int = None) -> bytes:
    query = db.query(DailyReport).filter(
        DailyReport.report_date >= start_date,
        DailyReport.report_date <= end_date,
    )
    if hall_id:
        query = query.filter(DailyReport.hall_id == hall_id)
    reports = query.order_by(DailyReport.report_date).all()

    wb = Workbook()
    ws = wb.active
    ws.title = "运营报表"

    headers = ["日期", "影厅ID", "场次数", "总座位数", "总入场人数", "上座率", "票房收入", "卖品收入", "新增会员"]
    ws.append(headers)

    for r in reports:
        ws.append([
            r.report_date,
            r.hall_id or "全部",
            r.total_showings,
            r.total_capacity,
            r.total_attendance,
            f"{r.attendance_rate:.2%}",
            r.ticket_revenue,
            r.concession_revenue,
            r.new_members,
        ])

    ws_concession = wb.create_sheet("卖品销量")
    ws_concession.append(["日期", "卖品名称", "销量"])
    for r in reports:
        if r.concession_sales:
            for name, qty in r.concession_sales.items():
                ws_concession.append([r.report_date, name, qty])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.read()
