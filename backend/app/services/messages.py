import asyncio
import logging
import re
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AppError
from app.models import (
    Activity,
    ActivityStaff,
    AdminUser,
    MessageBatch,
    MessageSubscription,
    MessageTemplate,
    Registration,
    SubscribeMessage,
    User,
)
from app.services.activities import ensure_activity_scope
from app.services.admin_auth import admin_data_scope
from app.services.wechat import send_subscribe_message
from app.utils.snowflake import next_id

logger = logging.getLogger(__name__)

TEMPLATE_REMIND = "EVENT_REMIND"
TEMPLATE_NOTICE = "ACTIVITY_CHANGED"
TYPE_REMIND = "activity_remind"
TYPE_NOTICE = "activity_notice"
CODE_BY_TYPE = {TYPE_REMIND: TEMPLATE_REMIND, TYPE_NOTICE: TEMPLATE_NOTICE}

DEFAULT_FIELD_CONFIG = {
    TEMPLATE_REMIND: {
        "activity": "thing4",
        "time": "date5",
        "organizer": "thing11",
        "participation": "thing12",
    },
    TEMPLATE_NOTICE: {
        "activity": "thing4",
        "time": "date3",
        "location": "thing6",
        "tip": "thing7",
    },
}
REMIND_PARTICIPATION = "请按时参加活动"
START_TIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$")
PUSH_STATUSES = {
    "pending",
    "entered",
    "waitlisted",
    "pending_payment",
    "approved",
    "checked_in",
}


def _parse_id(value: str | int | None, message: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise AppError(40003, message) from exc


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _clip(value: Any, length: int = 20) -> str:
    text = "" if value is None else str(value).strip()
    return text[:length]


def _format_wechat_time(value: datetime) -> str:
    return value.strftime("%Y-%m-%d %H:%M")


def _env_template_id(code: str) -> str:
    if code == TEMPLATE_REMIND:
        return (settings.wechat_remind_template_id or "").strip()
    if code == TEMPLATE_NOTICE:
        return (settings.wechat_notice_template_id or "").strip()
    return ""


def _template_fields(row: MessageTemplate | None, code: str) -> dict[str, str]:
    fields = dict(DEFAULT_FIELD_CONFIG[code])
    raw = row.field_config if row is not None else None
    if isinstance(raw, dict):
        for key, value in raw.items():
            if key in fields and isinstance(value, str) and value.strip():
                fields[key] = value.strip()
    return fields


def _effective_template(row: MessageTemplate | None, code: str) -> tuple[str, bool]:
    """返回 (template_id, enabled)；未配置的模板返回空字符串。"""
    db_id = (row.template_id or "").strip() if row is not None else ""
    env_id = _env_template_id(code)
    if db_id:
        return db_id, bool(row and row.enabled)
    if env_id:
        return env_id, True
    return "", False


def _template_dict(row: MessageTemplate | None, code: str) -> dict[str, Any]:
    template_id, enabled = _effective_template(row, code)
    return {
        "code": code,
        "name": "活动开始提醒" if code == TEMPLATE_REMIND else "活动通知",
        "templateId": row.template_id if row is not None else "",
        "enabled": bool(row.enabled) if row is not None else False,
        "effectiveTemplateId": template_id,
        "configured": bool(template_id and enabled),
        "fields": _template_fields(row, code),
    }


async def _load_template(session: AsyncSession, code: str) -> MessageTemplate | None:
    result = await session.execute(
        select(MessageTemplate).where(MessageTemplate.code == code)
    )
    return result.scalar_one_or_none()


async def _require_template(
    session: AsyncSession, code: str
) -> tuple[MessageTemplate, str, dict[str, str]]:
    row = await _load_template(session, code)
    template_id, enabled = _effective_template(row, code)
    if not template_id or not enabled:
        label = "活动开始提醒" if code == TEMPLATE_REMIND else "活动通知"
        raise AppError(40003, f"{label}订阅消息模板未配置或未启用")
    fields = _template_fields(row, code)
    return row, template_id, fields


def _build_template_data(
    fields: dict[str, str], values: dict[str, Any]
) -> dict[str, dict[str, str]]:
    data: dict[str, dict[str, str]] = {}
    for key, keyword in fields.items():
        if not keyword or key not in values:
            continue
        data[keyword] = {"value": _clip(values[key])}
    return data


async def get_public_config(session: AsyncSession) -> dict[str, Any]:
    configs: dict[str, Any] = {}
    for code in (TEMPLATE_REMIND, TEMPLATE_NOTICE):
        row = await _load_template(session, code)
        template_id, enabled = _effective_template(row, code)
        if code == TEMPLATE_REMIND:
            configs["remindConfigured"] = bool(template_id and enabled)
            configs["remindTemplateId"] = template_id if enabled else ""
        else:
            configs["noticeConfigured"] = bool(template_id and enabled)
            configs["noticeTemplateId"] = template_id if enabled else ""
    configs["configured"] = bool(
        configs["remindConfigured"] and configs["noticeConfigured"]
    )
    return configs


async def get_admin_templates(session: AsyncSession) -> list[dict[str, Any]]:
    result = []
    for code in (TEMPLATE_REMIND, TEMPLATE_NOTICE):
        row = await _load_template(session, code)
        result.append(_template_dict(row, code))
    return result


async def update_admin_template(
    session: AsyncSession,
    code: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    if code not in DEFAULT_FIELD_CONFIG:
        raise AppError(40401, "消息模板不存在")
    row = await _load_template(session, code)
    if row is None:
        row = MessageTemplate(
            id=next_id(),
            code=code,
            name="活动开始提醒" if code == TEMPLATE_REMIND else "活动通知",
            template_id="",
            enabled=0,
        )
        session.add(row)
    if payload.get("templateId") is not None:
        row.template_id = str(payload["templateId"] or "").strip()[:100]
    if payload.get("enabled") is not None:
        row.enabled = 1 if payload["enabled"] else 0
    if payload.get("fields") is not None:
        fields = payload["fields"]
        if not isinstance(fields, dict):
            raise AppError(40003, "模板字段配置不正确")
        allowed_keys = set(DEFAULT_FIELD_CONFIG[code])
        cleaned: dict[str, str] = {}
        for key in allowed_keys:
            raw = fields.get(key)
            if isinstance(raw, str) and raw.strip():
                cleaned[key] = raw.strip()[:50]
        row.field_config = cleaned
    await session.commit()
    return _template_dict(row, code)


async def record_subscriptions(
    session: AsyncSession,
    user: User,
    activity_id: str | int,
    accepted_types: list[str],
) -> dict[str, Any]:
    parsed_activity_id = _parse_id(activity_id, "活动参数不合法")
    activity = await session.get(Activity, parsed_activity_id)
    if activity is None or activity.deleted_at is not None:
        raise AppError(40401, "活动不存在")
    now = datetime.now()
    recorded: list[str] = []
    for template_type in accepted_types:
        code = CODE_BY_TYPE.get(template_type)
        if not code:
            continue
        result = await session.execute(
            select(MessageSubscription).where(
                MessageSubscription.user_id == user.id,
                MessageSubscription.activity_id == parsed_activity_id,
                MessageSubscription.template_code == code,
            )
        )
        row = result.scalar_one_or_none()
        if row is None:
            row = MessageSubscription(
                id=next_id(),
                user_id=user.id,
                activity_id=parsed_activity_id,
                template_code=code,
                accepted_count=0,
                used_count=0,
                last_accepted_at=now,
            )
            session.add(row)
        row.accepted_count = int(row.accepted_count or 0) + 1
        row.last_accepted_at = now
        recorded.append(template_type)
    await session.commit()
    status = await get_subscription_status(session, user.id, parsed_activity_id)
    status["acceptedTypes"] = recorded
    return status


async def get_subscription_status(
    session: AsyncSession, user_id: int, activity_id: int
) -> dict[str, bool]:
    result = await session.execute(
        select(MessageSubscription).where(
            MessageSubscription.user_id == user_id,
            MessageSubscription.activity_id == activity_id,
        )
    )
    available: dict[str, bool] = {TYPE_REMIND: False, TYPE_NOTICE: False}
    for row in result.scalars().all():
        template_type = {
            TEMPLATE_REMIND: TYPE_REMIND,
            TEMPLATE_NOTICE: TYPE_NOTICE,
        }.get(row.template_code)
        if template_type and int(row.accepted_count or 0) > int(row.used_count or 0):
            available[template_type] = True
    return {
        "reminderSubscribed": available[TYPE_REMIND],
        "noticeSubscribed": available[TYPE_NOTICE],
    }


async def _load_admin_activity(
    session: AsyncSession, admin: AdminUser, activity_id: int
) -> Activity:
    result = await session.execute(
        select(Activity).where(
            Activity.id == activity_id,
            Activity.deleted_at.is_(None),
        )
    )
    activity = result.scalar_one_or_none()
    if activity is None:
        raise AppError(40401, "活动不存在")
    await ensure_activity_scope(session, admin, activity)
    return activity


def _parse_session_id(session_id: str | int | None, activity: Activity) -> int | None:
    if session_id is None or str(session_id).strip().lower() in {
        "",
        "undefined",
        "null",
    }:
        return None
    parsed = _parse_id(session_id, "场次参数不合法")
    if not any(item.id == parsed for item in activity.sessions):
        raise AppError(40401, "场次不存在")
    return parsed


async def _load_recipient_users(
    session: AsyncSession,
    activity_id: int,
    session_id: int | None,
    statuses: list[str],
    user_ids: list[int] | None = None,
) -> tuple[int, dict[int, dict[str, Any]]]:
    if user_ids is not None and not user_ids:
        return 0, {}
    filters = [
        Registration.activity_id == activity_id,
        Registration.status.in_(statuses),
    ]
    if session_id is not None:
        filters.append(Registration.session_id == session_id)
    if user_ids is not None:
        filters.append(Registration.user_id.in_(user_ids))
    rows = await session.execute(
        select(
            Registration.user_id,
            Registration.display_name,
            Registration.session_id,
            User.openid,
            User.nickname,
            User.status,
        )
        .join(User, User.id == Registration.user_id)
        .where(*filters)
    )
    registration_count = 0
    users: dict[int, dict[str, Any]] = {}
    for user_id, display_name, reg_session_id, openid, nickname, user_status in rows.all():
        if user_status != 1:
            continue
        registration_count += 1
        item = users.setdefault(
            int(user_id),
            {
                "userId": int(user_id),
                "openid": openid,
                "nickname": nickname or "微信用户",
                "names": [],
                "sessionIds": set(),
                "registrationCount": 0,
            },
        )
        item["registrationCount"] += 1
        if display_name and display_name not in item["names"]:
            item["names"].append(display_name)
        if reg_session_id is not None:
            item["sessionIds"].add(int(reg_session_id))
    return registration_count, users


async def _subscription_rows(
    session: AsyncSession,
    activity_id: int,
    template_code: str,
    user_ids: list[int] | None = None,
) -> dict[int, MessageSubscription]:
    filters = [
        MessageSubscription.activity_id == activity_id,
        MessageSubscription.template_code == template_code,
    ]
    if user_ids is not None:
        if not user_ids:
            return {}
        filters.append(MessageSubscription.user_id.in_(user_ids))
    result = await session.execute(select(MessageSubscription).where(*filters))
    return {int(row.user_id): row for row in result.scalars().all()}


def _has_quota(row: MessageSubscription | None) -> bool:
    return bool(
        row is not None and int(row.accepted_count or 0) > int(row.used_count or 0)
    )


def _validate_statuses(statuses: list[str]) -> list[str]:
    cleaned = list(dict.fromkeys(statuses or []))
    if not cleaned or any(item not in PUSH_STATUSES for item in cleaned):
        raise AppError(40003, "报名状态参数不合法")
    return cleaned


async def get_recipients(
    session: AsyncSession,
    admin: AdminUser,
    activity_id: str | int,
    session_id: str | int | None = None,
    statuses: list[str] | None = None,
) -> dict[str, Any]:
    parsed_activity_id = _parse_id(activity_id, "活动参数不合法")
    activity = await _load_admin_activity(session, admin, parsed_activity_id)
    parsed_session_id = _parse_session_id(session_id, activity)
    cleaned_statuses = _validate_statuses(
        statuses or ["approved", "checked_in"]
    )
    registration_count, users = await _load_recipient_users(
        session, parsed_activity_id, parsed_session_id, cleaned_statuses
    )
    subscriptions = await _subscription_rows(
        session,
        parsed_activity_id,
        TEMPLATE_NOTICE,
        list(users.keys()),
    )
    subscribed = sum(
        1 for user_id in users if _has_quota(subscriptions.get(user_id))
    )
    row = await _load_template(session, TEMPLATE_NOTICE)
    template_id, enabled = _effective_template(row, TEMPLATE_NOTICE)
    user_items = [
        {
            "userId": str(user_id),
            "displayNames": item["names"],
            "nickname": item["nickname"],
            "registrationCount": item["registrationCount"],
            "subscribed": _has_quota(subscriptions.get(user_id)),
        }
        for user_id, item in sorted(users.items())
    ]
    return {
        "activityId": str(parsed_activity_id),
        "sessionId": str(parsed_session_id) if parsed_session_id is not None else None,
        "statuses": cleaned_statuses,
        "registrationCount": registration_count,
        "userCount": len(users),
        "subscribedUserCount": subscribed,
        "unsubscribedUserCount": len(users) - subscribed,
        "templateConfigured": bool(template_id and enabled),
        "users": user_items,
    }


async def _send_many(
    tasks: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    semaphore = asyncio.Semaphore(5)

    async def run_one(item: dict[str, Any]) -> dict[str, Any]:
        async with semaphore:
            try:
                result = await send_subscribe_message(
                    item["openid"],
                    item["template_id"],
                    item["data"],
                    page=item.get("page"),
                )
                return {"ok": True, "result": result}
            except Exception as exc:  # noqa: BLE001
                logger.warning("subscribe message request failed: %s", exc)
                return {"ok": False, "error": exc}

    return await asyncio.gather(*(run_one(item) for item in tasks))


def _wechat_result_fields(
    outcome: dict[str, Any],
) -> tuple[str, str | None, str | None, bool]:
    if not outcome.get("ok"):
        exc = outcome.get("error")
        message = getattr(exc, "message", None) or str(exc) or "发送失败"
        return "failed", "REQUEST_FAILED", message[:500], False
    result = outcome.get("result") or {}
    errcode = int(result.get("errcode") or 0)
    if errcode == 0:
        return "success", None, None, True
    return (
        "failed",
        str(errcode),
        str(result.get("errmsg") or "微信接口返回失败")[:500],
        False,
    )


async def push_manual_message(
    session: AsyncSession,
    admin: AdminUser,
    activity_id: str | int,
    session_id: str | int | None,
    statuses: list[str],
    content: str,
    user_ids: list[str | int] | None = None,
    activity_name: str | None = None,
    start_time: str | None = None,
    location: str | None = None,
) -> dict[str, Any]:
    parsed_activity_id = _parse_id(activity_id, "活动参数不合法")
    activity = await _load_admin_activity(session, admin, parsed_activity_id)
    parsed_session_id = _parse_session_id(session_id, activity)
    cleaned_statuses = _validate_statuses(statuses)
    notice = (content or "").strip()
    if not notice:
        raise AppError(40003, "请填写通知内容")
    if len(notice) > 20:
        raise AppError(40003, "通知内容不能超过20个字")
    _row, template_id, fields = await _require_template(session, TEMPLATE_NOTICE)
    selected_user_ids: list[int] | None = None
    if user_ids is not None:
        selected_user_ids = []
        for raw_user_id in user_ids:
            selected_user_ids.append(_parse_id(raw_user_id, "接收人参数不合法"))
        selected_user_ids = list(dict.fromkeys(selected_user_ids))
        if not selected_user_ids:
            raise AppError(40003, "请选择接收人")
    registration_count, users = await _load_recipient_users(
        session,
        parsed_activity_id,
        parsed_session_id,
        cleaned_statuses,
        user_ids=selected_user_ids,
    )
    if not users:
        raise AppError(40003, "没有符合条件的报名人")
    subscriptions = await _subscription_rows(
        session,
        parsed_activity_id,
        TEMPLATE_NOTICE,
        list(users.keys()),
    )
    start_at = activity.start_at
    default_location = activity.location_name
    if parsed_session_id is not None:
        session_item = next(
            (item for item in activity.sessions if item.id == parsed_session_id),
            None,
        )
        if session_item is not None:
            start_at = session_item.start_at
            default_location = session_item.location_name or default_location
    manual_activity_name = (activity_name or activity.title or "").strip()[:20]
    manual_start_time = (start_time or "").strip() or _format_wechat_time(start_at)
    if not START_TIME_RE.fullmatch(manual_start_time):
        raise AppError(40003, "开始时间格式应为 YYYY-MM-DD HH:MM")
    manual_location = (
        (location or "").strip() or default_location or "见活动详情"
    )[:20]
    page = f"pages/activity/detail?id={activity.id}"
    batch_id = next_id()
    batch = MessageBatch(
        id=batch_id,
        activity_id=parsed_activity_id,
        session_id=parsed_session_id,
        target_statuses=",".join(cleaned_statuses),
        content=notice,
        total_users=len(users),
        success_count=0,
        failed_count=0,
        created_by=admin.id,
    )
    session.add(batch)

    send_items: list[dict[str, Any]] = []
    unsubscribed_count = 0
    ordered_users = [users[key] for key in sorted(users)]
    for user in ordered_users:
        sub = subscriptions.get(user["userId"])
        if not _has_quota(sub):
            unsubscribed_count += 1
            continue
        data = _build_template_data(
            fields,
            {
                "activity": manual_activity_name,
                "time": manual_start_time,
                "location": manual_location,
                "tip": notice,
            },
        )
        send_items.append(
            {
                "user": user,
                "subscription": sub,
                "openid": user["openid"],
                "template_id": template_id,
                "data": data,
                "page": page,
            }
        )

    outcomes = await _send_many(send_items) if send_items else []
    now = datetime.now()
    success_count = 0
    failed_count = unsubscribed_count
    outcome_by_user = {
        item["user"]["userId"]: outcome
        for item, outcome in zip(send_items, outcomes, strict=False)
    }
    for user in ordered_users:
        if user["userId"] not in outcome_by_user:
            session.add(
                SubscribeMessage(
                    id=next_id(),
                    user_id=user["userId"],
                    openid=user["openid"],
                    template_code=TEMPLATE_NOTICE,
                    template_id=template_id,
                    activity_id=parsed_activity_id,
                    session_id=parsed_session_id,
                    message_type="manual_notice",
                    batch_id=batch_id,
                    page=page,
                    data={},
                    status="failed",
                    error_code="NO_SUBSCRIPTION",
                    error_msg="用户未订阅活动通知模板",
                    created_by=admin.id,
                )
            )
            continue
        outcome = outcome_by_user[user["userId"]]
        status, error_code, error_msg, ok = _wechat_result_fields(outcome)
        item = next(
            (entry for entry in send_items if entry["user"]["userId"] == user["userId"]),
            None,
        )
        if ok and item is not None and item.get("subscription") is not None:
            subscription = item["subscription"]
            subscription.used_count = int(subscription.used_count or 0) + 1
            success_count += 1
        else:
            failed_count += 1
        session.add(
            SubscribeMessage(
                id=next_id(),
                user_id=user["userId"],
                openid=user["openid"],
                template_code=TEMPLATE_NOTICE,
                template_id=template_id,
                activity_id=parsed_activity_id,
                session_id=parsed_session_id,
                message_type="manual_notice",
                batch_id=batch_id,
                page=page,
                data=item["data"] if item is not None else {},
                status=status,
                error_code=error_code,
                error_msg=error_msg,
                created_by=admin.id,
                sent_at=now if ok else None,
            )
        )
    batch.success_count = success_count
    batch.failed_count = failed_count
    await session.commit()
    return {
        "batchId": str(batch_id),
        "registrationCount": registration_count,
        "totalUsers": len(ordered_users),
        "successCount": success_count,
        "failedCount": failed_count,
        "unsubscribedCount": unsubscribed_count,
        "templateId": template_id,
    }


async def run_auto_reminders(session: AsyncSession) -> int:
    """发送活动/场次开始前的自动提醒，返回本次成功发送条数。"""
    row = await _load_template(session, TEMPLATE_REMIND)
    template_id, enabled = _effective_template(row, TEMPLATE_REMIND)
    if not template_id or not enabled:
        return 0
    fields = _template_fields(row, TEMPLATE_REMIND)
    now = datetime.now()
    result = await session.execute(
        select(Activity).where(
            Activity.status == "published",
            Activity.deleted_at.is_(None),
            Activity.remind_enabled == 1,
        )
    )
    activities = list(result.scalars().all())
    candidates: list[dict[str, Any]] = []
    for activity in activities:
        minutes = int(activity.remind_before_minutes or 120)
        if minutes <= 0:
            continue
        window_end = now + timedelta(minutes=minutes)
        schedules: list[tuple[int | None, datetime, str]] = []
        enabled_sessions = [item for item in activity.sessions if item.status == 1]
        if enabled_sessions:
            for session_item in enabled_sessions:
                if now < session_item.start_at <= window_end:
                    schedules.append(
                        (
                            session_item.id,
                            session_item.start_at,
                            session_item.location_name or activity.location_name,
                        )
                    )
        elif now < activity.start_at <= window_end:
            schedules.append((None, activity.start_at, activity.location_name))
        if not schedules:
            continue
        for session_id, start_at, _location in schedules:
            filters = [
                Registration.activity_id == activity.id,
                Registration.status.in_(("approved", "checked_in")),
            ]
            if session_id is not None:
                filters.append(Registration.session_id == session_id)
            else:
                filters.append(Registration.session_id.is_(None))
            rows = await session.execute(
                select(
                    Registration.user_id,
                    User.openid,
                    User.status,
                )
                .join(User, User.id == Registration.user_id)
                .where(*filters)
            )
            user_map: dict[int, str] = {}
            for user_id, openid, user_status in rows.all():
                if user_status == 1:
                    user_map[int(user_id)] = openid
            if not user_map:
                continue
            subscriptions = await _subscription_rows(
                session,
                activity.id,
                TEMPLATE_REMIND,
                list(user_map.keys()),
            )
            data = _build_template_data(
                fields,
                {
                    "activity": activity.title,
                    "time": _format_wechat_time(start_at),
                    "organizer": activity.organizer or "主办方",
                    "participation": REMIND_PARTICIPATION,
                },
            )
            for user_id, openid in user_map.items():
                sub = subscriptions.get(user_id)
                if not _has_quota(sub):
                    continue
                dedupe_key = (
                    f"auto_remind:{activity.id}:{session_id or 0}:"
                    f"{user_id}:{start_at.strftime('%Y%m%d%H%M')}"
                )
                candidates.append(
                    {
                        "activity_id": activity.id,
                        "session_id": session_id,
                        "user_id": user_id,
                        "openid": openid,
                        "subscription": sub,
                        "template_id": template_id,
                        "data": data,
                        "page": f"pages/activity/detail?id={activity.id}",
                        "dedupe_key": dedupe_key,
                    }
                )
    if not candidates:
        return 0
    keys = [item["dedupe_key"] for item in candidates]
    existing_result = await session.execute(
        select(SubscribeMessage.dedupe_key).where(
            SubscribeMessage.dedupe_key.in_(keys)
        )
    )
    existing_keys = {row[0] for row in existing_result.all() if row[0]}
    pending = [item for item in candidates if item["dedupe_key"] not in existing_keys]
    if not pending:
        return 0
    outcomes = await _send_many(pending)
    now = datetime.now()
    sent = 0
    for item, outcome in zip(pending, outcomes, strict=False):
        status, error_code, error_msg, ok = _wechat_result_fields(outcome)
        if ok:
            sent += 1
            subscription = item["subscription"]
            if subscription is not None:
                subscription.used_count = int(subscription.used_count or 0) + 1
            session.add(
                SubscribeMessage(
                    id=next_id(),
                    user_id=item["user_id"],
                    openid=item["openid"],
                    template_code=TEMPLATE_REMIND,
                    template_id=item["template_id"],
                    activity_id=item["activity_id"],
                    session_id=item["session_id"],
                    message_type="auto_remind",
                    dedupe_key=item["dedupe_key"],
                    page=item["page"],
                    data=item["data"],
                    status="success",
                    sent_at=now,
                )
            )
        elif error_code != "REQUEST_FAILED":
            session.add(
                SubscribeMessage(
                    id=next_id(),
                    user_id=item["user_id"],
                    openid=item["openid"],
                    template_code=TEMPLATE_REMIND,
                    template_id=item["template_id"],
                    activity_id=item["activity_id"],
                    session_id=item["session_id"],
                    message_type="auto_remind",
                    dedupe_key=item["dedupe_key"],
                    page=item["page"],
                    data=item["data"],
                    status="failed",
                    error_code=error_code,
                    error_msg=error_msg,
                )
            )
    await session.commit()
    return sent


async def list_message_records(
    session: AsyncSession,
    admin: AdminUser,
    page: int,
    page_size: int,
    activity_id: str | int | None = None,
    message_type: str | None = None,
) -> dict[str, Any]:
    if page < 1 or page_size < 1 or page_size > 100:
        raise AppError(40003, "分页参数不合法")
    filters = []
    if activity_id is not None and str(activity_id).strip():
        filters.append(
            SubscribeMessage.activity_id == _parse_id(activity_id, "活动参数不合法")
        )
    if message_type in {"auto_remind", "manual_notice"}:
        filters.append(SubscribeMessage.message_type == message_type)
    if admin_data_scope(admin) != "all":
        staff_activity_ids = select(ActivityStaff.activity_id).where(
            ActivityStaff.admin_id == admin.id
        )
        filters.append(SubscribeMessage.activity_id.in_(staff_activity_ids))
    total = int(
        await session.scalar(
            select(func.count()).select_from(SubscribeMessage).where(*filters)
        )
        or 0
    )
    result = await session.execute(
        select(SubscribeMessage)
        .where(*filters)
        .order_by(SubscribeMessage.created_at.desc(), SubscribeMessage.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    records = list(result.scalars().all())
    activity_ids = {item.activity_id for item in records if item.activity_id is not None}
    user_ids = {item.user_id for item in records}
    admin_ids = {item.created_by for item in records if item.created_by is not None}
    activities: dict[int, Activity] = {}
    if activity_ids:
        rows = await session.execute(select(Activity).where(Activity.id.in_(activity_ids)))
        activities = {item.id: item for item in rows.scalars().all()}
    users: dict[int, User] = {}
    if user_ids:
        rows = await session.execute(select(User).where(User.id.in_(user_ids)))
        users = {item.id: item for item in rows.scalars().all()}
    admins: dict[int, AdminUser] = {}
    if admin_ids:
        rows = await session.execute(
            select(AdminUser).where(AdminUser.id.in_(admin_ids))
        )
        admins = {item.id: item for item in rows.scalars().all()}
    items = []
    for item in records:
        activity = activities.get(item.activity_id) if item.activity_id else None
        user = users.get(item.user_id)
        operator = admins.get(item.created_by) if item.created_by else None
        items.append(
            {
                "id": str(item.id),
                "activityId": str(item.activity_id) if item.activity_id else None,
                "activityTitle": activity.title if activity else "-",
                "sessionId": str(item.session_id) if item.session_id else None,
                "messageType": item.message_type,
                "messageTypeText": "自动提醒"
                if item.message_type == "auto_remind"
                else "手动通知",
                "templateCode": item.template_code,
                "templateId": item.template_id,
                "status": item.status,
                "statusText": "成功" if item.status == "success" else "失败",
                "errorCode": item.error_code,
                "errorMsg": item.error_msg,
                "createdAt": _dt(item.created_at),
                "sentAt": _dt(item.sent_at),
                "operatorName": (
                    (operator.real_name or operator.username) if operator else None
                ),
                "user": {
                    "id": str(item.user_id),
                    "nickname": user.nickname if user else None,
                    "realName": user.real_name if user else None,
                },
            }
        )
    return {"list": items, "page": page, "pageSize": page_size, "total": total}
