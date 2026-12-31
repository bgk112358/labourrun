from collections import defaultdict
from datetime import datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.constants import DEFAULT_REGISTRATION_NOTICE
from app.core.exceptions import AppError
from app.models import (
    Activity,
    ActivitySession,
    ActivityStaff,
    AdminUser,
    Category,
    Form,
    Registration,
)
from app.schemas.activity import (
    ActivityCreateRequest,
    ActivityUpdateRequest,
    SessionIn,
    SessionUpdateRequest,
)
from app.services.admin_auth import admin_data_scope, admin_sees_frozen
from app.services.serializers import (
    activity_detail,
    activity_list_item,
    admin_activity_status,
    form_summary,
    session_dict,
)
from app.utils.snowflake import next_id

ACCEPTED_STATUSES = {"pending_payment", "approved", "checked_in"}


def _as_int(value: str | int | None) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise AppError(40003, "参数校验失败") from exc


def _validate_times(
    signup_start: datetime,
    signup_end: datetime,
    start: datetime,
    end: datetime,
) -> None:
    if not (signup_start < signup_end <= start < end):
        raise AppError(42303, "活动时间配置不合法")


async def _validate_category(session: AsyncSession, category_id: int) -> Category:
    category = await session.get(Category, category_id)
    if category is None or category.status != 1:
        raise AppError(40401, "类型不存在或已停用")
    return category


async def _resolve_category_id(
    session: AsyncSession,
    category_id: str | int | None,
    category_name: str | None,
) -> int:
    """解析活动类型；传入自定义名称时自动查找或创建类型。"""
    name = (category_name or "").strip()
    if name:
        if len(name) > 50:
            raise AppError(40003, "类型名称不能超过 50 个字")
        result = await session.execute(select(Category).where(Category.name == name))
        existing = result.scalar_one_or_none()
        if existing is not None:
            if existing.status != 1:
                raise AppError(40401, "该类型已停用，请更换类型名称")
            return existing.id
        max_sort = await session.scalar(select(func.max(Category.sort)))
        category = Category(
            id=next_id(),
            name=name,
            sort=int(max_sort or 0) + 1,
            status=1,
        )
        session.add(category)
        await session.flush()
        return category.id
    if category_id is None:
        raise AppError(40003, "请选择活动类型")
    if str(category_id) == "other":
        raise AppError(40003, "请输入类型名称")
    parsed = _as_int(category_id)
    if parsed is None:
        raise AppError(40003, "请选择活动类型")
    await _validate_category(session, parsed)
    return parsed


def _validate_sessions(activity: Activity, sessions: list[SessionIn]) -> None:
    if not sessions:
        return
    total = 0
    for item in sessions:
        if not (activity.start_at <= item.startAt < item.endAt <= activity.end_at):
            raise AppError(42303, "场次时间必须在活动时间内")
        total += item.quota
    if activity.quota is not None and total > activity.quota:
        raise AppError(
            42303,
            f"场次名额之和（{total}）不能超过活动总名额（{activity.quota}）",
        )


def _validate_session_quota(activity: Activity) -> None:
    if activity.quota is None:
        return
    total = sum(item.quota for item in activity.sessions if item.status == 1)
    if total > activity.quota:
        raise AppError(
            42303,
            f"场次名额之和（{total}）不能超过活动总名额（{activity.quota}）",
        )


def _apply_payload(activity: Activity, payload: ActivityCreateRequest) -> None:
    activity.title = payload.title
    activity.subtitle = payload.subtitle
    activity.cover_url = payload.coverUrl
    activity.image_urls = payload.images or None
    activity.summary = payload.summary
    activity.content = payload.content
    activity.organizer = payload.organizer
    activity.contact_name = payload.contactName
    activity.contact_phone = payload.contactPhone
    activity.signup_start_at = payload.signupStartAt
    activity.signup_end_at = payload.signupEndAt
    activity.start_at = payload.startAt
    activity.end_at = payload.endAt
    activity.location_name = payload.location.name
    activity.address = payload.location.address
    activity.latitude = payload.location.latitude
    activity.longitude = payload.location.longitude
    activity.quota = payload.quota
    activity.registration_mode = payload.registrationMode
    activity.waitlist_enabled = int(payload.waitlistEnabled)
    activity.pending_occupies_quota = int(payload.pendingOccupiesQuota)
    activity.require_member_no = int(payload.requireMemberNo)
    activity.submit_list_visibility = payload.submitListVisibility
    activity.submit_display_timing = payload.submitDisplayTiming
    activity.submit_display_content = payload.submitDisplayContent
    activity.submit_display_images = payload.submitDisplayImages or None
    activity.registration_notice = (
        payload.registrationNotice or DEFAULT_REGISTRATION_NOTICE
    )
    activity.max_registrations_per_user = payload.maxRegistrationsPerUser
    activity.fee = payload.fee
    activity.payment_timeout_minutes = payload.paymentTimeoutMinutes
    activity.refund_policy = payload.refundPolicy
    activity.checkin_enabled = int(payload.checkin.enabled)
    activity.checkin_methods = payload.checkin.methods or None
    activity.checkin_radius = payload.checkin.radius
    activity.checkin_before_minutes = payload.checkin.beforeMinutes
    activity.checkin_after_minutes = payload.checkin.afterMinutes
    activity.remind_before_minutes = payload.remindBeforeMinutes
    activity.remind_enabled = int(payload.remindEnabled)
    activity.share_title = payload.share.title if payload.share else None
    activity.share_image_url = payload.share.imageUrl if payload.share else None
    activity.sort = payload.sort


def _new_session(activity_id: int, payload: SessionIn, sort: int | None = None) -> ActivitySession:
    return ActivitySession(
        id=next_id(),
        activity_id=activity_id,
        name=payload.name,
        start_at=payload.startAt,
        end_at=payload.endAt,
        location_name=payload.locationName,
        address=payload.address,
        latitude=payload.latitude,
        longitude=payload.longitude,
        quota=payload.quota,
        sort=payload.sort if sort is None else sort,
        status=payload.status,
    )


async def _resolve_session_form_id(
    session: AsyncSession,
    activity_id: int,
    raw_form_id: str | int | None,
) -> int | None:
    if raw_form_id is None or str(raw_form_id).strip() == "":
        return None
    try:
        form_id = int(raw_form_id)
    except (TypeError, ValueError) as exc:
        raise AppError(40003, "报名表单参数不合法") from exc
    form = await session.get(Form, form_id)
    if form is None:
        raise AppError(40003, "报名表单不存在")
    if form.status != "published":
        raise AppError(40003, "报名表单未发布")
    return form.id


async def _first_published_form_id(session: AsyncSession) -> int | None:
    return await session.scalar(
        select(Form.id)
        .where(Form.status == "published")
        .order_by(Form.created_at.asc(), Form.id.asc())
        .limit(1)
    )


def _default_session(activity: Activity) -> ActivitySession:
    """活动未配置场次时自动生成一场默认场次。"""
    return ActivitySession(
        id=next_id(),
        activity_id=activity.id,
        name="第1场",
        start_at=activity.start_at,
        end_at=activity.end_at,
        location_name=None,
        address=None,
        latitude=None,
        longitude=None,
        quota=activity.quota if activity.quota and activity.quota > 0 else 50,
        sort=0,
        status=1,
    )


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
        .where(Registration.activity_id == activity.id, Registration.session_id.is_not(None))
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


async def _load_activity(session: AsyncSession, activity_id: int) -> Activity:
    result = await session.execute(
        select(Activity)
        .options(selectinload(Activity.sessions), selectinload(Activity.staff))
        .where(Activity.id == activity_id, Activity.deleted_at.is_(None))
    )
    activity = result.scalar_one_or_none()
    if activity is None:
        raise AppError(40401, "活动不存在")
    return activity


async def ensure_activity_scope(
    session: AsyncSession, admin: AdminUser, activity: Activity
) -> None:
    if activity.status == "frozen" and not admin_sees_frozen(admin):
        raise AppError(40302, "无数据权限", http_status=403)
    if admin_data_scope(admin) == "all":
        return
    result = await session.scalar(
        select(ActivityStaff.id).where(
            ActivityStaff.activity_id == activity.id,
            ActivityStaff.admin_id == admin.id,
        )
    )
    if result is None:
        raise AppError(40302, "无数据权限", http_status=403)


async def _current_form(session: AsyncSession, activity: Activity) -> Form | None:
    if activity.form_id is None:
        return None
    return await session.get(Form, activity.form_id)


async def _detail(
    session: AsyncSession, admin: AdminUser, activity: Activity
) -> dict[str, Any]:
    await ensure_activity_scope(session, admin, activity)
    counts = (await _counts_by_activity(session, [activity]))[activity.id]
    session_counts = await _session_counts(session, activity)
    form = await _current_form(session, activity)
    return activity_detail(
        activity,
        counts,
        form_summary(form),
        session_counts,
        has_registrations=counts["totalCount"] > 0,
    )


async def _form_status_map(
    session: AsyncSession, activities: list[Activity]
) -> dict[int, str]:
    form_ids = [activity.form_id for activity in activities if activity.form_id is not None]
    if not form_ids:
        return {}
    rows = await session.execute(
        select(Form.id, Form.status).where(Form.id.in_(form_ids))
    )
    return {form_id: status for form_id, status in rows.all()}


def _admin_status_filters(status: str, now: datetime) -> list:
    if status in {"preparing", "pending_publish"}:
        published_forms = select(Form.id).where(Form.status == "published")
        if status == "preparing":
            return [
                Activity.status == "draft",
                or_(
                    Activity.form_id.is_(None),
                    ~Activity.form_id.in_(published_forms),
                ),
            ]
        return [Activity.status == "draft", Activity.form_id.in_(published_forms)]
    if status == "published":
        return [Activity.status == "published", now < Activity.signup_start_at]
    if status == "registration":
        return [
            Activity.status == "published",
            Activity.signup_start_at <= now,
            now < Activity.signup_end_at,
        ]
    if status == "signup_closed":
        return [
            Activity.status == "published",
            Activity.signup_end_at <= now,
            now < Activity.start_at,
        ]
    if status == "ongoing":
        return [
            Activity.status == "published",
            Activity.start_at <= now,
            now < Activity.end_at,
        ]
    if status == "finished":
        return [Activity.status == "published", now >= Activity.end_at]
    if status == "displaying":
        # 与小程序活动列表口径一致：已发布、未删除且尚未结束
        return [Activity.status == "published", Activity.end_at > now]
    if status in {"draft", "offline", "frozen", "cancelled"}:
        return [Activity.status == status]
    raise AppError(40003, "活动状态参数不合法")


async def list_activities(
    session: AsyncSession,
    admin: AdminUser,
    page: int,
    page_size: int,
    keyword: str | None = None,
    status: str | None = None,
    category_id: str | int | None = None,
    sort: str = "createdAtDesc",
) -> dict[str, Any]:
    filters = [Activity.deleted_at.is_(None)]
    if keyword:
        filters.append(
            or_(
                Activity.title.like(f"%{keyword}%"),
                Activity.summary.like(f"%{keyword}%"),
            )
        )
    if status and status != "all":
        filters.extend(_admin_status_filters(status, datetime.now()))
    if category_id is not None:
        filters.append(Activity.category_id == _as_int(category_id))
    if not admin_sees_frozen(admin):
        filters.append(Activity.status != "frozen")
    if admin_data_scope(admin) != "all":
        filters.append(
            Activity.id.in_(
                select(ActivityStaff.activity_id).where(
                    ActivityStaff.admin_id == admin.id
                )
            )
        )

    total = await session.scalar(
        select(func.count()).select_from(Activity).where(*filters)
    )
    order = Activity.created_at.desc()
    if sort == "startAtAsc":
        order = Activity.start_at.asc()
    elif sort == "startAtDesc":
        order = Activity.start_at.desc()

    result = await session.execute(
        select(Activity)
        .options(selectinload(Activity.sessions), selectinload(Activity.staff))
        .where(*filters)
        .order_by(order)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    activities = list(result.scalars().all())
    counts = await _counts_by_activity(session, activities)
    form_status_map = await _form_status_map(session, activities)
    return {
        "list": [
            activity_list_item(
                activity,
                counts.get(activity.id, {}),
                form_status_map.get(activity.id),
            )
            for activity in activities
        ],
        "page": page,
        "pageSize": page_size,
        "total": int(total or 0),
    }


async def get_activity(
    session: AsyncSession, admin: AdminUser, activity_id: int
) -> dict[str, Any]:
    activity = await _load_activity(session, activity_id)
    return await _detail(session, admin, activity)


async def create_activity(
    session: AsyncSession, admin: AdminUser, payload: ActivityCreateRequest
) -> dict[str, Any]:
    _validate_times(
        payload.signupStartAt, payload.signupEndAt, payload.startAt, payload.endAt
    )
    if payload.registrationMode == "lottery" and payload.waitlistEnabled:
        raise AppError(42303, "抽签制不能开启候补")
    category_id = await _resolve_category_id(
        session, payload.categoryId, payload.categoryName
    )

    activity = Activity(
        id=next_id(),
        category_id=category_id,
        registration_mode=payload.registrationMode,
        status="draft",
        created_by=admin.id,
        version=0,
    )
    _apply_payload(activity, payload)
    # quota 在有场次时可为空，无场次时发布前必须填写
    if payload.sessions:
        _validate_sessions(activity, payload.sessions)

    session.add(activity)
    first_session_form_id: int | None = None
    if payload.sessions:
        for index, item in enumerate(payload.sessions):
            new_session = _new_session(activity.id, item, sort=index)
            new_session.form_id = await _resolve_session_form_id(
                session, activity.id, item.formId
            )
            if first_session_form_id is None and new_session.form_id is not None:
                first_session_form_id = new_session.form_id
            session.add(new_session)
    else:
        session.add(_default_session(activity))
    activity.form_id = first_session_form_id or await _first_published_form_id(session)
    await session.commit()
    return await get_activity(session, admin, activity.id)


async def update_activity(
    session: AsyncSession,
    admin: AdminUser,
    activity_id: int,
    payload: ActivityUpdateRequest,
) -> dict[str, Any]:
    activity = await _load_activity(session, activity_id)
    await ensure_activity_scope(session, admin, activity)
    if activity.version != payload.version:
        raise AppError(40901, "数据已被修改，请刷新后重试")

    data = payload.model_dump(exclude_unset=True)
    category_name = data.pop("categoryName", None)
    if "categoryId" in data:
        category_id = await _resolve_category_id(
            session, data.pop("categoryId"), category_name
        )
        activity.category_id = category_id
    elif category_name:
        activity.category_id = await _resolve_category_id(session, None, category_name)

    location = data.pop("location", None)
    if location is not None:
        activity.location_name = location["name"]
        activity.address = location.get("address")
        activity.latitude = location.get("latitude")
        activity.longitude = location.get("longitude")

    checkin = data.pop("checkin", None)
    if checkin is not None:
        activity.checkin_enabled = int(checkin["enabled"])
        activity.checkin_methods = checkin.get("methods") or None
        activity.checkin_radius = checkin.get("radius")
        activity.checkin_before_minutes = checkin["beforeMinutes"]
        activity.checkin_after_minutes = checkin["afterMinutes"]

    share = data.pop("share", None)
    if share is not None:
        activity.share_title = share.get("title")
        activity.share_image_url = share.get("imageUrl")

    data.pop("version", None)
    mapping = {
        "title": "title",
        "subtitle": "subtitle",
        "coverUrl": "cover_url",
        "images": "image_urls",
        "summary": "summary",
        "content": "content",
        "organizer": "organizer",
        "contactName": "contact_name",
        "contactPhone": "contact_phone",
        "signupStartAt": "signup_start_at",
        "signupEndAt": "signup_end_at",
        "startAt": "start_at",
        "endAt": "end_at",
        "quota": "quota",
        "registrationMode": "registration_mode",
        "waitlistEnabled": "waitlist_enabled",
        "pendingOccupiesQuota": "pending_occupies_quota",
        "requireMemberNo": "require_member_no",
        "submitListVisibility": "submit_list_visibility",
        "submitDisplayTiming": "submit_display_timing",
        "submitDisplayContent": "submit_display_content",
        "submitDisplayImages": "submit_display_images",
        "registrationNotice": "registration_notice",
        "maxRegistrationsPerUser": "max_registrations_per_user",
        "fee": "fee",
        "paymentTimeoutMinutes": "payment_timeout_minutes",
        "refundPolicy": "refund_policy",
        "remindBeforeMinutes": "remind_before_minutes",
        "remindEnabled": "remind_enabled",
        "sort": "sort",
    }
    for source, target in mapping.items():
        if source in data:
            value = data[source]
            if source in {
                "waitlistEnabled",
                "pendingOccupiesQuota",
                "requireMemberNo",
                "remindEnabled",
            }:
                value = int(value)
            if source == "images":
                value = value or None
            setattr(activity, target, value)

    _validate_times(
        activity.signup_start_at,
        activity.signup_end_at,
        activity.start_at,
        activity.end_at,
    )
    if activity.registration_mode == "lottery" and activity.waitlist_enabled:
        raise AppError(42303, "抽签制不能开启候补")

    counts = (await _counts_by_activity(session, [activity]))[activity.id]
    if activity.quota is not None and activity.quota < counts["approvedCount"]:
        raise AppError(42404, "名额不能低于已占用人数")

    if not activity.sessions:
        activity.sessions.append(_default_session(activity))
    _validate_session_quota(activity)
    if activity.form_id is None:
        activity.form_id = await _first_published_form_id(session)
    else:
        existing_form = await session.get(Form, activity.form_id)
        if existing_form is None or existing_form.status != "published":
            activity.form_id = await _first_published_form_id(session)

    activity.version += 1
    await session.commit()
    return await get_activity(session, admin, activity.id)


async def publish_activity(
    session: AsyncSession, admin: AdminUser, activity_id: int
) -> dict[str, Any]:
    activity = await _load_activity(session, activity_id)
    await ensure_activity_scope(session, admin, activity)
    if activity.status == "frozen":
        raise AppError(42301, "活动已冻结，请先解冻后再发布")
    if activity.status not in {"draft", "published", "offline", "cancelled"}:
        raise AppError(42301, f"当前状态（{activity.status}）不允许发布")
    _validate_times(
        activity.signup_start_at,
        activity.signup_end_at,
        activity.start_at,
        activity.end_at,
    )
    await _validate_category(session, activity.category_id)

    if activity.form_id is None:
        activity.form_id = await _first_published_form_id(session)
    else:
        existing_form = await session.get(Form, activity.form_id)
        if existing_form is None or existing_form.status != "published":
            activity.form_id = await _first_published_form_id(session)
    if activity.form_id is None:
        raise AppError(42303, "请先保存报名表单")
    form = await session.get(Form, activity.form_id)
    if form is None or form.status != "published":
        raise AppError(42303, "请先保存报名表单")

    if not activity.sessions:
        activity.sessions.append(_default_session(activity))
    enabled_sessions = [item for item in activity.sessions if item.status == 1]
    if enabled_sessions:
        _validate_session_quota(activity)
    elif activity.quota is None:
        raise AppError(42303, "请设置活动名额")

    was_published = activity.status == "published"
    activity.status = "published"
    if not was_published or activity.published_at is None:
        activity.published_at = datetime.now()
    activity.version += 1
    await session.commit()
    return await get_activity(session, admin, activity.id)


async def offline_activity(
    session: AsyncSession, admin: AdminUser, activity_id: int
) -> dict[str, Any]:
    activity = await _load_activity(session, activity_id)
    await ensure_activity_scope(session, admin, activity)
    if activity.status == "frozen":
        raise AppError(42301, "活动已冻结，不能下架")
    if activity.status == "offline":
        return await get_activity(session, admin, activity.id)
    activity.status = "offline"
    activity.version += 1
    await session.commit()
    return await get_activity(session, admin, activity.id)


async def freeze_activity(
    session: AsyncSession, admin: AdminUser, activity_id: int
) -> dict[str, Any]:
    activity = await _load_activity(session, activity_id)
    await ensure_activity_scope(session, admin, activity)
    if activity.status == "frozen":
        return await get_activity(session, admin, activity.id)
    form = await _current_form(session, activity)
    admin_status = admin_activity_status(
        activity,
        form.status if form else None,
    )
    if admin_status != "finished":
        raise AppError(42301, "只有已结束的活动才能冻结")
    activity.status = "frozen"
    activity.version += 1
    await session.commit()
    return await get_activity(session, admin, activity.id)


async def unfreeze_activity(
    session: AsyncSession, admin: AdminUser, activity_id: int
) -> dict[str, Any]:
    activity = await _load_activity(session, activity_id)
    await ensure_activity_scope(session, admin, activity)
    if activity.status != "frozen":
        raise AppError(42301, "当前活动未冻结")
    activity.status = "published"
    activity.version += 1
    await session.commit()
    return await get_activity(session, admin, activity.id)


async def delete_activity(
    session: AsyncSession, admin: AdminUser, activity_id: int
) -> None:
    activity = await _load_activity(session, activity_id)
    await ensure_activity_scope(session, admin, activity)
    if activity.status not in {"draft", "cancelled"}:
        raise AppError(42301, "请先下架或取消活动")
    total = await session.scalar(
        select(func.count()).select_from(Registration).where(
            Registration.activity_id == activity.id
        )
    )
    if total:
        raise AppError(42302, "活动已有报名，不能删除")
    activity.deleted_at = datetime.now()
    await session.commit()


async def list_sessions(
    session: AsyncSession, admin: AdminUser, activity_id: int
) -> list[dict[str, Any]]:
    activity = await _load_activity(session, activity_id)
    await ensure_activity_scope(session, admin, activity)
    counts = await _session_counts(session, activity)
    return [
        session_dict(item, counts.get(item.id), bool(activity.waitlist_enabled))
        for item in activity.sessions
    ]


async def create_session(
    session: AsyncSession,
    admin: AdminUser,
    activity_id: int,
    payload: SessionIn,
) -> dict[str, Any]:
    activity = await _load_activity(session, activity_id)
    await ensure_activity_scope(session, admin, activity)
    if not (activity.start_at <= payload.startAt < payload.endAt <= activity.end_at):
        raise AppError(42303, "场次时间必须在活动时间内")
    if activity.quota is not None:
        total = sum(item.quota for item in activity.sessions if item.status == 1)
        if total + payload.quota > activity.quota:
            raise AppError(
                42303,
                f"场次名额之和（{total + payload.quota}）不能超过活动总名额（{activity.quota}）",
            )
    form_id = await _resolve_session_form_id(session, activity.id, payload.formId)
    item = _new_session(activity.id, payload)
    item.form_id = form_id
    session.add(item)
    await session.commit()
    return session_dict(item, None, bool(activity.waitlist_enabled))


async def update_session(
    session: AsyncSession,
    admin: AdminUser,
    session_id: int,
    payload: SessionUpdateRequest,
) -> dict[str, Any]:
    item = await session.get(ActivitySession, session_id)
    if item is None:
        raise AppError(40401, "场次不存在")
    activity = await _load_activity(session, item.activity_id)
    await ensure_activity_scope(session, admin, activity)

    data = payload.model_dump(exclude_unset=True)
    if "formId" in data:
        item.form_id = await _resolve_session_form_id(
            session, activity.id, data.pop("formId")
        )
    if "startAt" in data or "endAt" in data:
        start_at = data.get("startAt", item.start_at)
        end_at = data.get("endAt", item.end_at)
        if not (activity.start_at <= start_at < end_at <= activity.end_at):
            raise AppError(42303, "场次时间必须在活动时间内")
        item.start_at = start_at
        item.end_at = end_at

    if "quota" in data:
        occupied = await session.scalar(
            select(func.count()).select_from(Registration).where(
                Registration.session_id == item.id,
                Registration.status.in_(ACCEPTED_STATUSES | {"pending"}),
            )
        )
        if data["quota"] < int(occupied or 0):
            raise AppError(42404, "名额不能低于已占用人数")
        item.quota = data["quota"]

    for source, target in {
        "name": "name",
        "locationName": "location_name",
        "address": "address",
        "latitude": "latitude",
        "longitude": "longitude",
        "sort": "sort",
        "status": "status",
    }.items():
        if source in data:
            setattr(item, target, data[source])

    if activity.quota is not None:
        other_total = sum(
            other.quota
            for other in activity.sessions
            if other.status == 1 and other.id != item.id
        )
        new_total = other_total + (item.quota if item.status == 1 else 0)
        if new_total > activity.quota:
            await session.rollback()
            raise AppError(
                42303,
                f"场次名额之和（{new_total}）不能超过活动总名额（{activity.quota}）",
            )

    await session.commit()
    counts = await _session_counts(session, activity)
    return session_dict(item, counts.get(item.id), bool(activity.waitlist_enabled))


async def delete_session(
    session: AsyncSession, admin: AdminUser, session_id: int
) -> None:
    item = await session.get(ActivitySession, session_id)
    if item is None:
        raise AppError(40401, "场次不存在")
    activity = await _load_activity(session, item.activity_id)
    await ensure_activity_scope(session, admin, activity)
    total = await session.scalar(
        select(func.count()).select_from(Registration).where(
            Registration.session_id == item.id
        )
    )
    if total:
        raise AppError(42302, "场次已有报名，不能删除")
    await session.delete(item)
    await session.commit()


async def list_categories(session: AsyncSession) -> list[dict[str, Any]]:
    result = await session.execute(
        select(Category).where(Category.status == 1).order_by(Category.sort)
    )
    return [
        {"id": str(item.id), "name": item.name, "iconUrl": item.icon_url}
        for item in result.scalars().all()
    ]
