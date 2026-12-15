from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import AppError
from app.models import Activity, ActivityStaff, AdminUser, CheckIn, Registration, User
from app.schemas.checkin import ManualCheckinRequest
from app.services.activities import _load_activity
from app.services.admin_auth import admin_data_scope, admin_sees_frozen
from app.services.serializers import checkin_dict
from app.utils.snowflake import next_id


async def _ensure_scope(
    session: AsyncSession, admin: AdminUser, activity_id: int
) -> None:
    if not admin_sees_frozen(admin):
        status = await session.scalar(
            select(Activity.status).where(Activity.id == activity_id)
        )
        if status == "frozen":
            raise AppError(40302, "无数据权限", http_status=403)
    if admin_data_scope(admin) == "all":
        return
    exists = await session.scalar(
        select(ActivityStaff.id).where(
            ActivityStaff.activity_id == activity_id,
            ActivityStaff.admin_id == admin.id,
        )
    )
    if exists is None:
        raise AppError(40302, "无数据权限", http_status=403)


async def list_checkins(
    session: AsyncSession,
    admin: AdminUser,
    page: int,
    page_size: int,
    activity_id: str | int | None = None,
    session_id: str | int | None = None,
    method: str | None = None,
    keyword: str | None = None,
) -> dict[str, Any]:
    filters = []
    if activity_id is not None:
        filters.append(CheckIn.activity_id == int(activity_id))
    if session_id is not None:
        filters.append(CheckIn.session_id == int(session_id))
    if method:
        filters.append(CheckIn.method == method)
    if keyword:
        token = f"%{keyword}%"
        user_ids = select(User.id).where(
            or_(User.nickname.like(token), User.phone.like(token))
        )
        registration_ids = select(Registration.id).where(
            or_(
                Registration.registration_no.like(token),
                Registration.display_name.like(token),
                Registration.display_phone.like(token),
                Registration.user_id.in_(user_ids),
            )
        )
        filters.append(CheckIn.registration_id.in_(registration_ids))
    if not admin_sees_frozen(admin):
        filters.append(
            CheckIn.activity_id.in_(
                select(Activity.id).where(Activity.status != "frozen")
            )
        )
    if admin_data_scope(admin) != "all":
        filters.append(
            CheckIn.activity_id.in_(
                select(ActivityStaff.activity_id).where(
                    ActivityStaff.admin_id == admin.id
                )
            )
        )

    total = await session.scalar(
        select(func.count()).select_from(CheckIn).where(*filters)
    )
    result = await session.execute(
        select(CheckIn)
        .where(*filters)
        .order_by(CheckIn.checked_in_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return {
        "list": [checkin_dict(item) for item in result.scalars().all()],
        "page": page,
        "pageSize": page_size,
        "total": int(total or 0),
    }


async def checkin_stats(
    session: AsyncSession,
    admin: AdminUser,
    activity_id: int,
    session_id: int | None = None,
) -> dict[str, Any]:
    activity = await _load_activity(session, activity_id)
    await _ensure_scope(session, admin, activity_id)

    registration_filters = [
        Registration.activity_id == activity.id,
        Registration.status.in_({"approved", "checked_in"}),
    ]
    if session_id is not None:
        registration_filters.append(Registration.session_id == session_id)
    approved = await session.scalar(
        select(func.count()).select_from(Registration).where(*registration_filters)
    )

    checkin_filters = [CheckIn.activity_id == activity.id]
    if session_id is not None:
        checkin_filters.append(CheckIn.session_id == session_id)
    checked_in = await session.scalar(
        select(func.count()).select_from(CheckIn).where(*checkin_filters)
    )

    method_rows = await session.execute(
        select(CheckIn.method, func.count())
        .where(*checkin_filters)
        .group_by(CheckIn.method)
    )
    by_method = {method: count for method, count in method_rows}

    session_rows = await session.execute(
        select(CheckIn.session_id, func.count())
        .where(*checkin_filters)
        .group_by(CheckIn.session_id)
    )
    by_session_counts = defaultdict(int)
    for session_key, count in session_rows:
        by_session_counts[session_key] = count

    by_session = []
    for item in activity.sessions:
        by_session.append(
            {
                "sessionId": str(item.id),
                "name": item.name,
                "checkedInCount": by_session_counts.get(item.id, 0),
            }
        )

    approved_count = int(approved or 0)
    checked_in_count = int(checked_in or 0)
    return {
        "activityId": str(activity.id),
        "approvedCount": approved_count,
        "checkedInCount": checked_in_count,
        "checkinRate": round(checked_in_count / approved_count, 4)
        if approved_count
        else 0,
        "byMethod": by_method,
        "bySession": by_session,
    }


async def manual_checkin(
    session: AsyncSession,
    admin: AdminUser,
    payload: ManualCheckinRequest,
) -> dict[str, Any]:
    registration_id = int(payload.registrationId)
    result = await session.execute(
        select(Registration)
        .options(selectinload(Registration.checkin))
        .where(Registration.id == registration_id)
    )
    registration = result.scalar_one_or_none()
    if registration is None:
        raise AppError(40401, "报名不存在")
    activity = await session.get(Activity, registration.activity_id)
    if activity is None:
        raise AppError(40401, "活动不存在")
    await _ensure_scope(session, admin, activity.id)

    if registration.status == "checked_in" or registration.checkin:
        checked_at = (
            registration.checkin.checked_in_at.isoformat()
            if registration.checkin
            else None
        )
        raise AppError(
            44002,
            "已签到",
            data={"checkedInAt": checked_at} if checked_at else None,
        )
    if registration.status != "approved":
        raise AppError(44005, "当前报名不可签到")

    now = datetime.now()
    if not payload.force:
        start = registration.session.start_at if registration.session else activity.start_at
        end = registration.session.end_at if registration.session else activity.end_at
        window_start = start - timedelta(minutes=activity.checkin_before_minutes)
        window_end = end + timedelta(minutes=activity.checkin_after_minutes)
        if not (window_start <= now <= window_end):
            raise AppError(44001, "签到未开始或已结束")

    checkin = CheckIn(
        id=next_id(),
        activity_id=activity.id,
        session_id=registration.session_id,
        registration_id=registration.id,
        user_id=registration.user_id,
        method="manual",
        checked_in_at=now,
        operator_id=admin.id,
        device_info=(payload.remark or "admin-manual")[:200],
    )
    session.add(checkin)
    registration.status = "checked_in"
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise AppError(44002, "已签到") from exc

    result = await session.execute(select(CheckIn).where(CheckIn.id == checkin.id))
    return checkin_dict(result.scalar_one())
