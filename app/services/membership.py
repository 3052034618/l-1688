from datetime import datetime

from sqlalchemy.orm import Session

from app.config import MEMBER_TIERS, POINT_REDEEM_TICKET, POINT_REDEEM_CONCESSION
from app.models.models import Member, MemberTier, PointRecord, PointType, Order, OrderStatus, User, NotificationType
from app.services.seat_lock import create_notification
from app.services.inventory import deduct_concession_stock


def get_member_tier(total_spent: float) -> MemberTier:
    if total_spent >= MEMBER_TIERS["platinum"]["threshold"]:
        return MemberTier.platinum
    elif total_spent >= MEMBER_TIERS["gold"]["threshold"]:
        return MemberTier.gold
    elif total_spent >= MEMBER_TIERS["silver"]["threshold"]:
        return MemberTier.silver
    return MemberTier.normal


def calculate_discount_and_points(member: Member, amount: float) -> dict:
    tier_info = MEMBER_TIERS.get(member.tier.value, MEMBER_TIERS["normal"])
    discount = tier_info["discount"]
    points_rate = tier_info["points_rate"]
    discount_amount = round(amount * (1 - discount), 2)
    final_amount = round(amount * discount, 2)
    earned_points = int(final_amount * points_rate)
    return {
        "original_amount": amount,
        "discount_rate": discount,
        "discount_amount": discount_amount,
        "final_amount": final_amount,
        "points_earned": earned_points,
        "points_rate": points_rate,
    }


def update_member_after_purchase(db: Session, member: Member, final_amount: float, earned_points: int, order_id: int = None):
    old_tier = member.tier
    member.total_spent += final_amount
    member.points += earned_points
    member.updated_at = datetime.utcnow()

    new_tier = get_member_tier(member.total_spent)
    if new_tier != old_tier:
        member.tier = new_tier
        create_notification(
            db, member.user_id, NotificationType.member_upgrade,
            "会员等级提升",
            f"恭喜！您已升级为{new_tier.value}会员，享受更多优惠",
        )

    if earned_points > 0:
        record = PointRecord(
            member_id=member.id,
            points=earned_points,
            point_type=PointType.earn,
            description=f"消费获得积分",
            order_id=order_id,
        )
        db.add(record)
    db.commit()


def redeem_points(db: Session, member: Member, redeem_type: str, item_id: int = None, points: int = 0) -> dict:
    if member.points < points:
        raise ValueError("积分不足")

    if redeem_type == "ticket":
        required = POINT_REDEEM_TICKET
        desc = "兑换影票"
    elif redeem_type == "concession":
        required = POINT_REDEEM_CONCESSION
        desc = "兑换卖品"
        if item_id:
            deduct_concession_stock(db, item_id, 1)
    else:
        raise ValueError("无效的兑换类型")

    if points < required:
        raise ValueError(f"兑换{redeem_type}需要{required}积分，当前仅使用{points}积分")

    member.points -= points
    member.updated_at = datetime.utcnow()

    record = PointRecord(
        member_id=member.id,
        points=points,
        point_type=PointType.redeem,
        description=desc,
    )
    db.add(record)
    db.commit()
    db.refresh(member)

    return {
        "success": True,
        "remaining_points": member.points,
        "redeemed_points": points,
        "redeem_type": redeem_type,
    }
