import hashlib
import random
import secrets
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models import AdminUser, LotteryDraw, Registration
from app.services.activities import _load_activity, ensure_activity_scope
from app.services.serializers import activity_capacity
from app.utils.snowflake import next_id

OCCUPIED_STATUSES = {"pending_payment", "approved", "checked_in"}


def _draw_dict(draw: LotteryDraw) -> dict[str, Any]:
    return {
        "id": str(draw.id),
        "activityId": str(draw.activity_id),
        "sessionId": str(draw.session_id) if draw.session_id is not None else None,
        "drawNo": draw.draw_no,
        "quota": draw.quota,
        "participantCount": draw.participant_count,
        "winnerCount": draw.winner_count,
        "randomSeedHash": draw.random_seed_hash,
        "status": draw.status,
        "drawnBy": str(draw.drawn_by),
        "drawnAt": draw.drawn_at.isoformat() if draw.drawn_at else None,
    }


async def get_lottery_state(
    session: AsyncSession, admin: AdminUser, activity_id: int
) -> dict[str, Any]:
    activity = await _load_activity(session, activity_id)
    await ensure_activity_scope(session, admin, activity)

    regs_result = await session.execute(
        select(Registration).where(Registration.activity_id == activity.id)
    )
    registrations = list(regs_result.scalars().all())
    sessions_sorted = sorted(activity.sessions, key=lambda item: (item.sort, item.id))

    buckets = []
    if sessions_sorted:
        bucket_defs = [
            (item.id, item.name, item.quota) for item in sessions_sorted
        ]
    else:
        bucket_defs = [(None, "全部", activity_capacity(activity))]

    for session_id, name, quota in bucket_defs:
        if session_id is None:
            items = registrations
        else:
            items = [item for item in registrations if item.session_id == session_id]
        entered = sum(1 for item in items if item.status == "entered")
        won = sum(1 for item in items if item.lottery_result == "won")
        lost = sum(1 for item in items if item.status == "lost")
        occupied = sum(1 for item in items if item.status in OCCUPIED_STATUSES)
        remaining = max(quota - occupied, 0) if quota is not None else None
        can_draw = (
            activity.registration_mode == "lottery"
            and datetime.now() >= activity.signup_end_at
            and entered > 0
            and (remaining is None or remaining > 0)
        )
        buckets.append(
            {
                "sessionId": str(session_id) if session_id is not None else None,
                "sessionName": name,
                "quota": quota,
                "occupiedCount": occupied,
                "remainingQuota": remaining,
                "enteredCount": entered,
                "wonCount": won,
                "lostCount": lost,
                "canDraw": can_draw,
            }
        )

    draws_result = await session.execute(
        select(LotteryDraw)
        .where(LotteryDraw.activity_id == activity.id)
        .order_by(LotteryDraw.drawn_at.desc(), LotteryDraw.id.desc())
    )
    return {
        "activity": {
            "id": str(activity.id),
            "title": activity.title,
            "registrationMode": activity.registration_mode,
            "signupEndAt": activity.signup_end_at.isoformat()
            if activity.signup_end_at
            else None,
            "hasSessions": bool(sessions_sorted),
            "canDrawAny": any(item["canDraw"] for item in buckets),
        },
        "buckets": buckets,
        "draws": [_draw_dict(item) for item in draws_result.scalars().all()],
    }


async def draw_lottery(
    session: AsyncSession,
    admin: AdminUser,
    activity_id: int,
    session_id: str | int | None = None,
) -> dict[str, Any]:
    activity = await _load_activity(session, activity_id)
    await ensure_activity_scope(session, admin, activity)
    if activity.registration_mode != "lottery":
        raise AppError(45001, "当前活动不是抽签制")
    if datetime.now() < activity.signup_end_at:
        raise AppError(45001, "报名截止后才能抽签")

    target_session = None
    parsed_session_id: int | None = None
    if session_id is not None and str(session_id).strip():
        try:
            parsed_session_id = int(session_id)
        except (TypeError, ValueError) as exc:
            raise AppError(40003, "场次ID不合法") from exc
        target_session = next(
            (item for item in activity.sessions if item.id == parsed_session_id),
            None,
        )
        if target_session is None:
            raise AppError(40401, "场次不存在")
    elif activity.sessions:
        raise AppError(40003, "请选择需要抽签的场次")

    reg_query = select(Registration).where(Registration.activity_id == activity.id)
    if target_session is not None:
        reg_query = reg_query.where(Registration.session_id == target_session.id)
    elif activity.sessions:
        reg_query = reg_query.where(Registration.session_id.is_(None))
    regs_result = await session.execute(reg_query)
    registrations = list(regs_result.scalars().all())

    participants = [item for item in registrations if item.status == "entered"]
    if not participants:
        raise AppError(45001, "没有待抽签的报名记录")

    quota = target_session.quota if target_session is not None else activity_capacity(activity)
    occupied = sum(1 for item in registrations if item.status in OCCUPIED_STATUSES)
    remaining = (quota - occupied) if quota is not None else len(participants)
    if remaining <= 0:
        raise AppError(45001, "当前没有可抽取的名额")
    winner_count = min(remaining, len(participants))

    seed = secrets.token_hex(16)
    rng = random.Random(seed)
    winners = rng.sample(participants, winner_count)
    winner_ids = {item.id for item in winners}
    for item in participants:
        if item.id in winner_ids:
            item.status = "approved"
            item.lottery_result = "won"
        else:
            item.status = "lost"
            item.lottery_result = "lost"

    draw_no_query = select(func.max(LotteryDraw.draw_no)).where(
        LotteryDraw.activity_id == activity.id
    )
    if target_session is not None:
        draw_no_query = draw_no_query.where(
            LotteryDraw.session_id == target_session.id
        )
    else:
        draw_no_query = draw_no_query.where(LotteryDraw.session_id.is_(None))
    max_draw_no = await session.scalar(draw_no_query)
    session.add(
        LotteryDraw(
            id=next_id(),
            activity_id=activity.id,
            session_id=target_session.id if target_session is not None else None,
            draw_no=int(max_draw_no or 0) + 1,
            quota=winner_count,
            participant_count=len(participants),
            winner_count=winner_count,
            random_seed_hash=hashlib.sha256(seed.encode()).hexdigest(),
            status="finished",
            drawn_by=admin.id,
            drawn_at=datetime.now(),
        )
    )
    await session.commit()
    return await get_lottery_state(session, admin, activity.id)
