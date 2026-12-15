import re
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import AppError
from app.models import (
    Activity,
    ActivitySession,
    AuditRecord,
    CheckIn,
    Form,
    Registration,
    User,
)
from app.schemas.c_end import RegistrationCancelRequest, RegistrationCreateRequest
from app.services.blacklist import match_blacklist
from app.services.c_end_serializers import (
    ACTIVE_STATUSES,
    registration_detail_public,
    registration_list_item_public,
    server_time,
)
from app.services.serializers import STATUS_TEXT, activity_capacity, form_dict
from app.services.waitlist import promote_one
from app.utils.snowflake import next_id

PHONE_RE = re.compile(r"^1[3-9]\d{9}$")
ID_CARD_RE = re.compile(r"^\d{17}[\dXx]$")
ID_WEIGHTS = (7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2)
ID_CHECK_CODES = "10X98765432"


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _empty(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str) and not value.strip():
        return True
    if isinstance(value, (list, dict)) and not value:
        return True
    return False


def _check_id_card(value: str) -> bool:
    if not ID_CARD_RE.fullmatch(value):
        return False
    total = sum(int(value[index]) * ID_WEIGHTS[index] for index in range(17))
    return value[-1].upper() == ID_CHECK_CODES[total % 11]


def _option_values(field) -> set[str]:
    return {
        str(option.get("value"))
        for option in (field.options or [])
        if isinstance(option, dict) and option.get("value") is not None
    }


def _field_visible(field, data: dict[str, Any]) -> bool:
    condition = field.conditional or {}
    if not condition:
        return True
    other_key = condition.get("field")
    if not other_key:
        return True
    current = data.get(str(other_key))
    expected = condition.get("value")
    operator = condition.get("operator", "eq")
    if operator == "eq":
        return current == expected
    if operator == "ne":
        return current != expected
    if operator == "in":
        values = expected if isinstance(expected, list) else [expected]
        if isinstance(current, list):
            return any(item in values for item in current)
        return current in values
    return True


def _validate_value(field, raw: Any) -> Any:
    label = field.label
    field_type = field.type

    if field_type in {"text", "textarea", "phone", "idcard", "date", "datetime", "region"}:
        if not isinstance(raw, str):
            raise AppError(40003, f"{label}格式不正确")
        value = raw.strip()
    elif field_type == "number":
        if isinstance(raw, bool):
            raise AppError(40003, f"{label}格式不正确")
        try:
            value = int(raw) if str(raw).lstrip("-").isdigit() else float(raw)
        except (TypeError, ValueError) as exc:
            raise AppError(40003, f"{label}格式不正确") from exc
    elif field_type in {"radio", "select"}:
        if not isinstance(raw, (str, int, float)):
            raise AppError(40003, f"{label}格式不正确")
        if str(raw) not in _option_values(field):
            raise AppError(40003, f"{label}选项不正确")
        value = raw
    elif field_type == "checkbox":
        if not isinstance(raw, list) or len(raw) > 20:
            raise AppError(40003, f"{label}格式不正确")
        allowed = _option_values(field)
        if any(str(item) not in allowed for item in raw):
            raise AppError(40003, f"{label}选项不正确")
        value = raw
    elif field_type in {"image", "file"}:
        items = raw if isinstance(raw, list) else [raw]
        if len(items) > 20 or any(not isinstance(item, str) for item in items):
            raise AppError(40003, f"{label}格式不正确")
        value = items
    elif field_type == "agreement":
        if raw is not True:
            raise AppError(40003, f"请勾选{label}")
        value = True
    else:
        raise AppError(40003, f"{label}字段类型不支持")

    validation = field.validation or {}
    if isinstance(value, str):
        pattern = validation.get("regex")
        if pattern:
            try:
                if not re.fullmatch(str(pattern), value):
                    raise AppError(40003, f"{label}格式不正确")
            except re.error as exc:
                raise AppError(50000, "表单校验配置错误") from exc
        if validation.get("minLength") is not None and len(value) < int(
            validation["minLength"]
        ):
            raise AppError(40003, f"{label}长度不足")
        if validation.get("maxLength") is not None and len(value) > int(
            validation["maxLength"]
        ):
            raise AppError(40003, f"{label}长度超出限制")
    if isinstance(value, (int, float)):
        if validation.get("min") is not None and value < validation["min"]:
            raise AppError(40003, f"{label}小于最小值")
        if validation.get("max") is not None and value > validation["max"]:
            raise AppError(40003, f"{label}超过最大值")

    if field_type == "phone" and not PHONE_RE.fullmatch(value):
        raise AppError(40003, f"{label}格式不正确")
    if field_type == "idcard" and not _check_id_card(value):
        raise AppError(40003, f"{label}格式不正确")
    return value


def validate_form_data(form: Form, payload: RegistrationCreateRequest) -> dict[str, Any]:
    if payload.agreementAccepted is not True:
        raise AppError(40003, "请先阅读并同意报名须知")

    data = payload.formData or {}
    cleaned: dict[str, Any] = {}
    for field in form.fields:
        if field.status != 1 or field.type == "description":
            continue
        if not _field_visible(field, data):
            continue
        raw = data.get(field.field_key)
        if _empty(raw):
            if field.required:
                raise AppError(40003, f"请填写{field.label}")
            continue
        cleaned[field.field_key] = _validate_value(field, raw)
    return cleaned


def _contact_values(
    form: Form, user: User, cleaned: dict[str, Any]
) -> tuple[list[str], list[str]]:
    """从表单字段类型/标签和用户资料中提取手机号、姓名。"""
    phones: list[str] = []
    names: list[str] = []
    for field in form.fields:
        if field.status != 1:
            continue
        value = cleaned.get(field.field_key)
        if not isinstance(value, str) or not value.strip():
            continue
        key = field.field_key.lower()
        if field.type == "phone" or "phone" in key or "mobile" in key:
            phones.append(value.strip())
        if (
            field.type in {"text", "textarea"}
            and (
                "name" in key
                or "姓名" in field.label
                or "名字" in field.label
            )
        ):
            names.append(value.strip())
    if user.phone:
        phones.append(user.phone)
    if user.real_name:
        names.append(user.real_name)
    return list(dict.fromkeys(phones)), list(dict.fromkeys(names))


def _display_values(
    form: Form, user: User, cleaned: dict[str, Any]
) -> tuple[str, str | None]:
    phones, names = _contact_values(form, user, cleaned)
    name = names[0] if names else (user.nickname or "微信用户")
    phone = phones[0] if phones else None
    return name, phone


async def _load_activity_for_update(session: AsyncSession, activity_id: int) -> Activity:
    result = await session.execute(
        select(Activity)
        .options(selectinload(Activity.sessions))
        .where(
            Activity.id == activity_id,
            Activity.status == "published",
            Activity.deleted_at.is_(None),
        )
        .with_for_update()
    )
    activity = result.scalar_one_or_none()
    if activity is None:
        raise AppError(42001, "活动不存在或未发布")
    return activity


async def _load_form(session: AsyncSession, activity: Activity) -> Form:
    if activity.form_id is None:
        raise AppError(42001, "报名表单未发布")
    result = await session.execute(
        select(Form)
        .options(selectinload(Form.fields))
        .where(Form.id == activity.form_id, Form.status == "published")
    )
    form = result.scalar_one_or_none()
    if form is None:
        raise AppError(42001, "报名表单未发布")
    return form


def _session_of(activity: Activity, session_id: str | int | None) -> ActivitySession | None:
    enabled = [item for item in activity.sessions if item.status == 1]
    if not enabled:
        if session_id is not None:
            raise AppError(42007, "活动没有可报名场次")
        return None
    if session_id is None:
        raise AppError(42007, "请选择场次")
    try:
        target_id = int(session_id)
    except (TypeError, ValueError) as exc:
        raise AppError(42007, "场次不存在") from exc
    session = next((item for item in enabled if item.id == target_id), None)
    if session is None:
        raise AppError(42007, "场次不存在或已停用")
    return session


async def _occupied(
    session: AsyncSession,
    activity: Activity,
    session_id: int | None,
) -> int:
    statuses = {"pending_payment", "approved", "checked_in"}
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


async def _duplicate_exists(
    session: AsyncSession, activity_id: int, user_id: int
) -> bool:
    result = await session.scalar(
        select(Registration.id)
        .where(
            Registration.activity_id == activity_id,
            Registration.user_id == user_id,
            Registration.status.in_(ACTIVE_STATUSES),
        )
        .limit(1)
    )
    return result is not None


async def _next_waitlist_no(
    session: AsyncSession, activity_id: int, session_id: int | None
) -> int:
    filters = [
        Registration.activity_id == activity_id,
        Registration.waitlist_no.is_not(None),
    ]
    if session_id is not None:
        filters.append(Registration.session_id == session_id)
    else:
        filters.append(Registration.session_id.is_(None))
    current = await session.scalar(select(func.max(Registration.waitlist_no)).where(*filters))
    return int(current or 0) + 1


def _submit_response(registration: Registration) -> dict[str, Any]:
    if registration.status == "approved":
        next_action = "view"
    elif registration.status in {"pending", "waitlisted", "entered"}:
        next_action = "wait"
    elif registration.status == "pending_payment":
        next_action = "pay"
    else:
        next_action = "none"
    return {
        "registrationId": str(registration.id),
        "registrationNo": registration.registration_no,
        "status": registration.status,
        "statusText": STATUS_TEXT.get(registration.status, registration.status),
        "needPay": registration.status == "pending_payment",
        "payment": None,
        "waitlistPosition": registration.waitlist_no,
        "nextAction": next_action,
        "serverTime": server_time(),
    }


async def submit_registration(
    session: AsyncSession,
    activity_id: int,
    user: User,
    payload: RegistrationCreateRequest,
    submit_ip: str | None = None,
) -> dict[str, Any]:
    activity = await _load_activity_for_update(session, activity_id)
    now = datetime.now()

    if not (activity.signup_start_at <= now < activity.signup_end_at):
        if now < activity.signup_start_at:
            raise AppError(42002, "报名未开始")
        raise AppError(42003, "报名已截止")

    if activity.fee > 0:
        raise AppError(43001, "收费报名支付功能待接入")

    if activity.require_member_no and not user.member_no:
        raise AppError(42006, "请先填写工会会员号")

    session_item = _session_of(activity, payload.sessionId)
    form = await _load_form(session, activity)
    if payload.formVersion != form.version:
        raise AppError(42010, "报名表单已更新，请刷新后重试")

    cleaned = validate_form_data(form, payload)
    phones, names = _contact_values(form, user, cleaned)
    if await match_blacklist(session, phones, names):
        raise AppError(42012, "请联系工作人员报名")

    if await _duplicate_exists(session, activity.id, user.id):
        raise AppError(42005, "你已报名该活动，请勿重复提交")

    session_id = session_item.id if session_item else None
    capacity = session_item.quota if session_item else activity_capacity(activity)
    occupied = await _occupied(session, activity, session_id)
    activity_occupied = await _occupied(session, activity, None)

    full = capacity is not None and occupied >= capacity
    if (
        session_id is not None
        and activity.quota is not None
        and activity_occupied >= activity.quota
    ):
        full = True

    if activity.registration_mode == "lottery":
        status = "entered"
        waitlist_no = None
    elif full:
        if not activity.waitlist_enabled:
            code = 42007 if session_id is not None else 42004
            raise AppError(code, "名额已满")
        status = "waitlisted"
        waitlist_no = await _next_waitlist_no(session, activity.id, session_id)
    else:
        status = "pending" if activity.registration_mode == "audit" else "approved"
        waitlist_no = None

    display_name, display_phone = _display_values(form, user, cleaned)
    if not display_phone:
        raise AppError(42011, "请填写手机号")
    if not user.phone:
        user.phone = display_phone
    registration = Registration(
        id=next_id(),
        registration_no="",
        activity_id=activity.id,
        session_id=session_id,
        user_id=user.id,
        form_id=form.id,
        form_snapshot=form_dict(form),
        form_data=cleaned,
        member_no_snapshot=user.member_no,
        display_name=display_name,
        display_phone=display_phone,
        status=status,
        waitlist_no=waitlist_no,
        lottery_result="none",
        source="self",
        submit_ip=submit_ip,
        submitted_at=now,
    )
    registration.registration_no = (
        f"R{now:%Y%m%d%H%M%S}{str(registration.id)[-6:]}"
    )
    session.add(registration)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise AppError(42005, "你已报名该活动，请勿重复提交") from exc

    return _submit_response(registration)


async def list_registrations(
    session: AsyncSession,
    user: User,
    page: int,
    page_size: int,
    status: str | None = None,
    activity_id: str | int | None = None,
) -> dict[str, Any]:
    if page < 1 or page_size < 1 or page_size > 50:
        raise AppError(40003, "分页参数不合法")
    filters = [Registration.user_id == user.id]
    status = (status or "").strip()
    if status.lower() in {"", "all", "undefined", "null"}:
        status = None
    if status and status not in {"all", "cancelled"}:
        if status not in ACTIVE_STATUSES | {"rejected", "lost", "cancelled"}:
            raise AppError(40003, "报名状态参数不合法")
        filters.append(Registration.status == status)
    elif status == "cancelled":
        filters.append(Registration.status == "cancelled")
    if activity_id is not None and str(activity_id).strip().lower() not in {
        "",
        "undefined",
        "null",
    }:
        try:
            filters.append(Registration.activity_id == int(activity_id))
        except (TypeError, ValueError) as exc:
            raise AppError(40003, "活动参数不合法") from exc

    total = int(
        await session.scalar(
            select(func.count()).select_from(Registration).where(*filters)
        )
        or 0
    )
    result = await session.execute(
        select(Registration)
        .options(selectinload(Registration.checkin))
        .where(*filters)
        .order_by(Registration.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    registrations = list(result.scalars().all())
    return {
        "list": [registration_list_item_public(item) for item in registrations],
        "page": page,
        "pageSize": page_size,
        "total": total,
        "serverTime": server_time(),
    }


async def _load_registration(
    session: AsyncSession, registration_id: int, user_id: int
) -> Registration:
    result = await session.execute(
        select(Registration)
        .options(
            selectinload(Registration.audits).selectinload(AuditRecord.operator),
            selectinload(Registration.checkin).selectinload(CheckIn.operator),
            selectinload(Registration.payment),
        )
        .where(Registration.id == registration_id, Registration.user_id == user_id)
    )
    registration = result.scalar_one_or_none()
    if registration is None:
        raise AppError(40401, "报名不存在")
    return registration


async def get_registration(
    session: AsyncSession, registration_id: int, user: User
) -> dict[str, Any]:
    registration = await _load_registration(session, registration_id, user.id)
    return registration_detail_public(registration)


async def cancel_registration(
    session: AsyncSession,
    registration_id: int,
    user: User,
    payload: RegistrationCancelRequest,
) -> dict[str, Any]:
    registration = await _load_registration(session, registration_id, user.id)
    if registration.status == "cancelled":
        return {
            "registrationId": str(registration.id),
            "status": "cancelled",
            "statusText": "已取消",
            "refund": None,
            "serverTime": server_time(),
        }

    if registration.status == "checked_in":
        raise AppError(42009, "已签到，不能取消")
    if registration.status not in {"pending", "waitlisted", "pending_payment", "approved"}:
        raise AppError(42009, "当前状态不可取消")
    if datetime.now() > registration.activity.signup_end_at:
        raise AppError(42009, "报名已截止，不能取消")
    if registration.payment and registration.payment.status == "paid":
        raise AppError(43003, "退款功能待接入")

    registration.status = "cancelled"
    registration.cancelled_at = datetime.now()
    registration.cancel_reason = payload.reason
    if registration.payment and registration.payment.status == "unpaid":
        registration.payment.status = "closed"
    await session.flush()
    await promote_one(
        session,
        registration.activity,
        registration.session_id,
    )
    await session.commit()
    return {
        "registrationId": str(registration.id),
        "status": "cancelled",
        "statusText": "已取消",
        "refund": None,
        "serverTime": server_time(),
    }
