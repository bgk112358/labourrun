from collections import defaultdict
from datetime import datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import AppError
from app.models import Activity, Form, Registration, User
from app.services.c_end_serializers import (
    ACTIVE_STATUSES,
    activity_card,
    activity_detail_public,
    form_schema,
)
from app.services.serializers import display_status as activity_display_status

ACCEPTED_STATUSES = {"pending_payment", "approved", "checked_in"}


def _page_args(page: int, page_size: int) -> tuple[int, int]:
    if page < 1 or page_size < 1 or page_size > 50:
        raise AppError(40003, "分页参数不合法")
    return page, page_size


async def _counts_by_activity(
    session: AsyncSession, activities: list[Activity]
) -> dict[int, dict[str, int]]:
    ids = [activity.id for activity in activities]
    if not ids:
        return {}
    rows = await session.execute(
        select(Registration.activity_id, Registration.status, func.count())
        .where(Registration.activity_id.in_(ids))
        .group_by(Registration.activity_id, Registration.status)
    )
    by_status: dict[int, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for activity_id, status, count in rows:
        by_status[activity_id][status] = count

    result: dict[int, dict[str, int]] = {}
    for activity in activities:
        counts = by_status.get(activity.id, {})
        approved = sum(counts.get(status, 0) for status in ACCEPTED_STATUSES)
        if activity.pending_occupies_quota:
            approved += counts.get("pending", 0)
        result[activity.id] = {
            "approvedCount": approved,
            "pendingCount": counts.get("pending", 0),
            "waitlistedCount": counts.get("waitlisted", 0),
            "checkedInCount": counts.get("checked_in", 0),
            "totalCount": sum(counts.values()),
        }
    return result


async def _session_counts(
    session: AsyncSession, activity: Activity
) -> dict[int, dict[str, int]]:
    rows = await session.execute(
        select(Registration.session_id, Registration.status, func.count())
        .where(
            Registration.activity_id == activity.id,
            Registration.session_id.is_not(None),
        )
        .group_by(Registration.session_id, Registration.status)
    )
    by_session: dict[int, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for session_id, status, count in rows:
        by_session[session_id][status] = count

    result: dict[int, dict[str, int]] = {}
    for session_id, counts in by_session.items():
        approved = sum(counts.get(status, 0) for status in ACCEPTED_STATUSES)
        if activity.pending_occupies_quota:
            approved += counts.get("pending", 0)
        result[session_id] = {
            "approvedCount": approved,
            "pendingCount": counts.get("pending", 0),
            "waitlistedCount": counts.get("waitlisted", 0),
            "checkedInCount": counts.get("checked_in", 0),
            "totalCount": sum(counts.values()),
        }
    return result


async def _load_published_activity(session: AsyncSession, activity_id: int) -> Activity:
    result = await session.execute(
        select(Activity)
        .options(selectinload(Activity.sessions))
        .where(
            Activity.id == activity_id,
            Activity.status == "published",
            Activity.deleted_at.is_(None),
        )
    )
    activity = result.scalar_one_or_none()
    if activity is None:
        raise AppError(40401, "活动不存在或未发布")
    return activity


async def _published_form(session: AsyncSession, activity: Activity) -> Form | None:
    if activity.form_id is None:
        return None
    result = await session.execute(
        select(Form)
        .options(selectinload(Form.fields))
        .where(Form.id == activity.form_id, Form.status == "published")
    )
    return result.scalar_one_or_none()


async def _my_registration(
    session: AsyncSession, activity_id: int, user: User | None
) -> Registration | None:
    if user is None:
        return None
    result = await session.execute(
        select(Registration)
        .options(selectinload(Registration.checkin))
        .where(
            Registration.activity_id == activity_id,
            Registration.user_id == user.id,
            Registration.status.in_(ACTIVE_STATUSES),
        )
        .order_by(Registration.created_at.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()


async def list_activities(
    session: AsyncSession,
    page: int,
    page_size: int,
    category_id: str | None = None,
    keyword: str | None = None,
    display_status_value: str | None = None,
    sort: str = "latest",
) -> dict[str, Any]:
    page, page_size = _page_args(page, page_size)
    now = datetime.now()
    filters = [
        Activity.status == "published",
        Activity.deleted_at.is_(None),
        Activity.end_at > now,
    ]
    if category_id and category_id not in {"all", "0"}:
        try:
            filters.append(Activity.category_id == int(category_id))
        except ValueError as exc:
            raise AppError(40003, "分类参数不合法") from exc
    if keyword:
        keyword = keyword.strip()
        if len(keyword) > 50:
            raise AppError(40003, "搜索关键词过长")
        filters.append(
            or_(
                Activity.title.like(f"%{keyword}%"),
                Activity.summary.like(f"%{keyword}%"),
            )
        )

    base = select(Activity).options(selectinload(Activity.sessions)).where(*filters)
    if sort == "start_soon":
        base = base.order_by(Activity.start_at.asc())
    elif sort == "hot":
        base = base.order_by(Activity.view_count.desc(), Activity.published_at.desc())
    else:
        base = base.order_by(Activity.published_at.desc(), Activity.id.desc())

    if display_status_value:
        result = await session.execute(base)
        activities = list(result.scalars().all())
        counts = await _counts_by_activity(session, activities)
        filtered = [
            item
            for item in activities
            if activity_display_status(item, counts.get(item.id, {}))
            == display_status_value
        ]
        total = len(filtered)
        start = (page - 1) * page_size
        activities = filtered[start : start + page_size]
    else:
        total = int(
            await session.scalar(
                select(func.count()).select_from(Activity).where(*filters)
            )
            or 0
        )
        result = await session.execute(
            base.offset((page - 1) * page_size).limit(page_size)
        )
        activities = list(result.scalars().all())
        counts = await _counts_by_activity(session, activities)

    return {
        "list": [activity_card(item, counts.get(item.id, {})) for item in activities],
        "page": page,
        "pageSize": page_size,
        "total": total,
        "serverTime": datetime.now().isoformat(),
    }


async def get_activity(
    session: AsyncSession, activity_id: int, user: User | None
) -> dict[str, Any]:
    activity = await _load_published_activity(session, activity_id)
    counts = (await _counts_by_activity(session, [activity]))[activity.id]
    session_counts = await _session_counts(session, activity)
    form = await _published_form(session, activity)
    my_registration = await _my_registration(session, activity.id, user)

    activity.view_count += 1
    await session.commit()

    data = activity_detail_public(
        activity, counts, session_counts, form, my_registration
    )
    session_success_rows = await session.execute(
        select(Registration.session_id, func.count())
        .where(
            Registration.activity_id == activity.id,
            Registration.status.in_(("approved", "checked_in")),
            Registration.session_id.is_not(None),
        )
        .group_by(Registration.session_id)
    )
    session_success = {
        str(session_id): int(count)
        for session_id, count in session_success_rows.all()
    }
    for item in data.get("sessions", []):
        item["successCount"] = session_success.get(item["id"], 0)
    visibility = activity.submit_list_visibility or "hidden"
    if visibility == "hidden":
        data["registrantInfo"] = {"visibility": "hidden"}
    else:
        rows = await session.execute(
            select(
                User.nickname,
                User.avatar_url,
                Registration.session_id,
                Registration.submitted_at,
            )
            .join(Registration, Registration.user_id == User.id)
            .where(
                Registration.activity_id == activity.id,
                Registration.status.in_(("approved", "checked_in")),
            )
            .order_by(Registration.submitted_at.asc(), Registration.id.asc())
        )
        records = rows.all()
        users: list[dict[str, Any]] = []
        if visibility == "avatar_nickname":
            users = [
                {
                    "nickname": (nickname or "微信用户"),
                    "avatarUrl": avatar_url,
                }
                for nickname, avatar_url, _, _ in records
            ]
        elif visibility == "avatar":
            users = [
                {"avatarUrl": avatar_url} for _, avatar_url, _, _ in records
            ]
        unassigned_count = sum(1 for _, _, session_id, _ in records if session_id is None)
        data["registrantInfo"] = {
            "visibility": visibility,
            "count": len(records),
            "unassignedCount": unassigned_count,
            "users": users,
        }
    return data


async def _resolve_public_form(
    session: AsyncSession,
    activity: Activity,
    session_id: str | None = None,
) -> Form:
    form_id = activity.form_id
    if session_id is not None and str(session_id).strip() != "":
        try:
            target_id = int(session_id)
        except (TypeError, ValueError) as exc:
            raise AppError(42007, "场次不存在") from exc
        target = next(
            (item for item in activity.sessions if item.status == 1 and item.id == target_id),
            None,
        )
        if target is None:
            raise AppError(42007, "场次不存在或已停用")
        if target.form_id is not None:
            form_id = target.form_id
    if form_id is None:
        raise AppError(42001, "报名表单未发布")
    result = await session.execute(
        select(Form)
        .options(selectinload(Form.fields))
        .where(
            Form.id == form_id,
            Form.status == "published",
        )
    )
    form = result.scalar_one_or_none()
    if form is None:
        raise AppError(42001, "报名表单未发布")
    return form


async def get_form(
    session: AsyncSession,
    activity_id: int,
    user: User | None,
    session_id: str | None = None,
) -> dict[str, Any]:
    activity = await _load_published_activity(session, activity_id)
    form = await _resolve_public_form(session, activity, session_id)
    return form_schema(form, activity, user)
