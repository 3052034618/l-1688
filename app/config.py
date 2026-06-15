import os

SECRET_KEY = os.getenv("SECRET_KEY", "cinema-smart-mgmt-secret-key-2024")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 120

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./cinema.db")

SEAT_LOCK_MINUTES = 15
INVENTORY_SAFETY_RATIO = 0.2

REPORT_HOUR = 0
REPORT_MINUTE = 5

MEMBER_TIERS = {
    "normal": {"discount": 1.0, "points_rate": 1.0, "threshold": 0},
    "silver": {"discount": 0.95, "points_rate": 1.5, "threshold": 500},
    "gold": {"discount": 0.9, "points_rate": 2.0, "threshold": 2000},
    "platinum": {"discount": 0.85, "points_rate": 3.0, "threshold": 5000},
}

POINT_REDEEM_TICKET = 800
POINT_REDEEM_CONCESSION = 200
