from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Activity, ActivitySession, Registration

ACCEPTED_STATUSES = {"pending_payment", "approved", "checked_in"}


async def _occupied(
    session: AsyncSession,
    activity: Activity,
    session_id: int | None,
) -> int:
    statuses = set(ACCEPTED_STATUSES)
    if activity.pending_occupies_quota:
        statuses.add("pending")
    filters = [
        Registration.activity_id == activity.id,
        Registration.status.in_(statuses),
    ]
    if session_id is not None:
        filters.append(Registration.session_id == session_id)
    count = await session.scalar(
        select(func.count()).select_from(Registration).where(*filters)
    )
    return int(count or 0)


async def promote_one(
    session: AsyncSession,
    activity: Activity,
    session_id: int | None,
    capacity: int | None = None,
) -> Registration | None:
    """候补队列按序号转正一个名额；调用方负责 commit。"""
    if not activity.waitlist_enabled:
        return None

    filters = [
        Registration.activity_id == activity.id,
        Registration.status == "waitlisted",
    ]
    if session_id is not None:
        filters.append(Registration.session_id == session_id)
    else:
        filters.append(Registration.session_id.is_(None))

    result = await session.execute(
        select(Registration)
        .where(*filters)
        .order_by(Registration.waitlist_no.asc(), Registration.submitted_at.asc())
        .limit(1)
        .with_for_update()
    )
    registration = result.scalar_one_or_none()
    if registration is None:
        return None

    if capacity is None:
        if session_id is not None:
            item = await session.get(ActivitySession, session_id)
            capacity = item.quota if item else None
        elif activity.quota is not None:
            capacity = activity.quota
        else:
            capacity = await session.scalar(
                select(func.sum(ActivitySession.quota)).where(
                    ActivitySession.activity_id == activity.id,
                    ActivitySession.status == 1,
                )
            )
            capacity = int(capacity) if capacity is not None else None

    occupied = await _occupied(session, activity, session_id)
    if capacity is not None and occupied >= capacity:
        return None
    if (
        session_id is not None
        and activity.quota is not None
        and await _occupied(session, activity, None) >= activity.quota
    ):
        return None

    registration.status = "pending" if activity.registration_mode == "audit" else "approved"
    registration.waitlist_no = None
    registration.updated_at = datetime.now()
    return registration
