import asyncio
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.database import SessionLocal
from app.services.seat_lock import release_expired_locks
from app.services.inventory import check_inventory_levels
from app.services.report_gen import generate_daily_report, generate_hall_reports
from app.services.notification import notify_seat_release, notify_inventory_alert

scheduler = AsyncIOScheduler()


async def task_release_expired_locks():
    db = SessionLocal()
    try:
        released_user_ids = release_expired_locks(db)
        for uid in released_user_ids:
            await notify_seat_release(db, uid, "您锁定的座位因超时未支付已自动释放，请重新选座")
    finally:
        db.close()


async def task_check_inventory():
    db = SessionLocal()
    try:
        results = check_inventory_levels(db)
        for r in results:
            if r.get("status") != "already_pending":
                from app.models.models import Concession
                item = db.query(Concession).filter(Concession.id == r["concession_id"]).first()
                if item:
                    await notify_inventory_alert(db, item.name, item.stock, item.safety_stock)
    finally:
        db.close()


async def task_daily_report():
    db = SessionLocal()
    try:
        yesterday = (datetime.utcnow() - __import__("datetime").timedelta(days=1)).strftime("%Y-%m-%d")
        generate_daily_report(db, yesterday)
        generate_hall_reports(db, yesterday)
    finally:
        db.close()


def setup_scheduler():
    scheduler.add_job(task_release_expired_locks, "interval", minutes=1, id="release_locks")
    scheduler.add_job(task_check_inventory, "interval", minutes=5, id="check_inventory")
    scheduler.add_job(task_daily_report, "cron", hour=0, minute=5, id="daily_report")
    return scheduler
