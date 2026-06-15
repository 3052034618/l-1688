import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import engine, Base, SessionLocal
from app.routers import auth, ws
from app.tasks.scheduler_tasks import setup_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    _init_default_data()
    sched = setup_scheduler()
    sched.start()
    yield
    sched.shutdown()


app = FastAPI(
    title="智慧影院综合管理系统",
    description="影片排期智能推荐 | 在线选座购票 | 卖品库存管理 | 会员积分体系 | 运营报表 | 实时通知",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _init_default_data():
    from app.models.models import User, UserRole, Hall, Seat, Member, MemberTier
    from app.utils.auth import get_password_hash
    db = SessionLocal()
    try:
        if not db.query(User).filter(User.username == "admin").first():
            admin = User(username="admin", hashed_password=get_password_hash("admin123"), role=UserRole.admin, is_active=True)
            db.add(admin)
        if not db.query(User).filter(User.username == "cashier1").first():
            cashier = User(username="cashier1", hashed_password=get_password_hash("cashier123"), role=UserRole.cashier, is_active=True)
            db.add(cashier)
        if not db.query(User).filter(User.username == "member1").first():
            member_user = User(username="member1", hashed_password=get_password_hash("member123"), role=UserRole.member, is_active=True)
            db.add(member_user)
            db.commit()
            db.refresh(member_user)
            member = Member(user_id=member_user.id, tier=MemberTier.normal, points=1000, total_spent=0.0)
            db.add(member)
        db.commit()

        if db.query(Hall).count() == 0:
            halls_data = [
                {"name": "1号厅-IMAX", "capacity": 280, "hall_type": "IMAX"},
                {"name": "2号厅-3D", "capacity": 180, "hall_type": "3D"},
                {"name": "3号厅-普通", "capacity": 150, "hall_type": "普通"},
                {"name": "4号厅-VIP", "capacity": 60, "hall_type": "VIP"},
            ]
            for h in halls_data:
                hall = Hall(name=h["name"], capacity=h["capacity"], hall_type=h["hall_type"])
                db.add(hall)
                db.commit()
                db.refresh(hall)
                rows = "ABCDEFGHIJ"[:h["capacity"] // 10]
                for row_ch in rows:
                    for col in range(1, 11):
                        seat_type = "vip" if h["hall_type"] == "VIP" else ("couple" if row_ch in "IJ" and col % 2 == 1 else "normal")
                        seat = Seat(hall_id=hall.id, row_label=row_ch, col_num=col, seat_type=seat_type)
                        db.add(seat)
            db.commit()
    finally:
        db.close()


from app.routers.auth import router as auth_router
from app.routers.movie import router as movie_router
from app.routers.hall import router as hall_router
from app.routers.schedule import router as schedule_router
from app.routers.order import router as order_router
from app.routers.concession import router as concession_router
from app.routers.member import router as member_router
from app.routers.notification import router as notification_router
from app.routers.report import router as report_router
from app.routers.ws import router as ws_router

app.include_router(auth_router)
app.include_router(movie_router)
app.include_router(hall_router)
app.include_router(schedule_router)
app.include_router(order_router)
app.include_router(concession_router)
app.include_router(member_router)
app.include_router(notification_router)
app.include_router(report_router)
app.include_router(ws_router)


@app.get("/", tags=["系统"])
def root():
    return {"name": "智慧影院综合管理系统", "version": "1.0.0", "docs": "/docs"}


@app.get("/health", tags=["系统"])
def health():
    return {"status": "ok"}
