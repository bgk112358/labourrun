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
from app.schemas.c_end import (
    RegistrationBatchUpdateRequest,
    RegistrationCancelRequest,
    RegistrationCreateRequest,
)
from app.services.blacklist import match_blacklist
from app.services.c_end_serializers import (
    ACTIVE_STATUSES,
    EDITABLE_STATUSES,
    _mask_registration_form_data,
    registration_detail_public,
    registration_list_item_public,
    server_time,
)
from app.services.messages import get_subscription_status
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


def _validate_entry_data(form: Form, data: dict[str, Any]) -> dict[str, Any]:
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


def validate_form_data(form: Form, payload: RegistrationCreateRequest) -> dict[str, Any]:
    if payload.agreementAccepted is not True:
        raise AppError(40003, "请先阅读并同意报名须知")
    return _validate_entry_data(form, payload.formData or {})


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


async def _load_form(
    session: AsyncSession,
    activity: Activity,
    session_item: ActivitySession | None = None,
) -> Form:
    form_id = activity.form_id
    if session_item is not None and session_item.form_id is not None:
        form_id = session_item.form_id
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

    session_item = _session_of(activity, payload.sessionId)
    form = await _load_form(session, activity, session_item)
    if payload.formVersion != form.version:
        raise AppError(42010, "报名表单已更新，请刷新后重试")
    if payload.agreementAccepted is not True:
        raise AppError(40003, "请先阅读并同意报名须知")

    entry_data_list = (
        [item.formData or {} for item in payload.registrations]
        if payload.registrations is not None
        else [payload.formData or {}]
    )
    if not entry_data_list:
        raise AppError(40003, "请至少填写一份报名信息")
    if len(entry_data_list) > 50:
        raise AppError(40003, "一次提交报名人数过多")

    max_per_user = int(activity.max_registrations_per_user or 1)
    existing_rows = await session.execute(
        select(Registration.display_name).where(
            Registration.activity_id == activity.id,
            Registration.user_id == user.id,
            Registration.status.in_(ACTIVE_STATUSES),
        )
    )
    existing_names_raw = [row[0] for row in existing_rows.all()]
    existing_count = len(existing_names_raw)
    if existing_count + len(entry_data_list) > max_per_user:
        remain = max_per_user - existing_count
        if remain <= 0:
            raise AppError(
                42015, f"同一微信号本活动最多可报名 {max_per_user} 人，你已达到上限"
            )
        raise AppError(
            42015,
            f"同一微信号本活动最多可报名 {max_per_user} 人，你当前还可报名 {remain} 人",
        )

    def name_key(value: str | None) -> str:
        return (value or "").strip().lower()

    existing_name_keys = {
        name_key(name) for name in existing_names_raw if name_key(name)
    }
    seen_names = set(existing_name_keys)
    prepared: list[dict[str, Any]] = []
    all_phones: list[str] = []
    all_names: list[str] = []
    for index, raw_data in enumerate(entry_data_list, start=1):
        cleaned = _validate_entry_data(form, raw_data)
        phones, names = _contact_values(form, user, cleaned)
        display_name, display_phone = _display_values(form, user, cleaned)
        if not display_phone:
            raise AppError(42011, f"第 {index} 个报名人请填写手机号")
        key = name_key(display_name)
        if key in seen_names:
            if key in existing_name_keys:
                raise AppError(
                    42015,
                    f"报名人「{display_name}」在本活动已报名，同一微信号同一活动姓名不能重复",
                )
            raise AppError(
                40003,
                f"第 {index} 个报名人与其他报名人姓名重复，同一微信号同一活动姓名必须不同",
            )
        seen_names.add(key)
        all_phones.extend(phones)
        all_names.extend(names)
        prepared.append(
            {
                "cleaned": cleaned,
                "display_name": display_name,
                "display_phone": display_phone,
            }
        )

    if await match_blacklist(session, all_phones, all_names):
        raise AppError(42012, "请联系工作人员报名")

    session_id = session_item.id if session_item else None
    capacity = session_item.quota if session_item else activity_capacity(activity)
    occupied = await _occupied(session, activity, session_id)
    activity_occupied = await _occupied(session, activity, None)
    next_waitlist_no = await _next_waitlist_no(session, activity.id, session_id)

    created: list[Registration] = []
    batch_id = next_id()
    for index, item in enumerate(prepared, start=1):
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
                if len(prepared) > 1:
                    raise AppError(code, f"名额不足，无法报名第 {index} 人")
                raise AppError(code, "名额已满")
            status = "waitlisted"
            waitlist_no = next_waitlist_no
            next_waitlist_no += 1
        else:
            status = "pending" if activity.registration_mode == "audit" else "approved"
            waitlist_no = None

        occupies = status in {"pending_payment", "approved", "checked_in"} or (
            status == "pending" and activity.pending_occupies_quota
        )
        if occupies:
            if capacity is not None:
                occupied += 1
            activity_occupied += 1

        cleaned = item["cleaned"]
        display_name = item["display_name"]
        display_phone = item["display_phone"]
        if not user.phone:
            user.phone = display_phone
        member_no_snapshot = user.member_no
        for field in form.fields:
            if field.status != 1:
                continue
            value = cleaned.get(field.field_key)
            if not isinstance(value, str) or not value.strip():
                continue
            key = field.field_key.lower()
            if "member" in key or "会员号" in field.label:
                member_no_snapshot = value.strip()
                break
        if not user.member_no and member_no_snapshot:
            user.member_no = member_no_snapshot
        registration = Registration(
            id=next_id(),
            registration_no="",
            batch_id=batch_id,
            activity_id=activity.id,
            session_id=session_id,
            user_id=user.id,
            form_id=form.id,
            form_snapshot=form_dict(form),
            form_data=cleaned,
            member_no_snapshot=member_no_snapshot,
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
        created.append(registration)

    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise AppError(42005, "报名提交失败，请重试") from exc

    responses = [_submit_response(item) for item in created]
    result = dict(responses[0])
    result["count"] = len(responses)
    result["registrations"] = responses
    return result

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
    if status is None:
        # 默认“全部”只展示有效报名，与“我的”页面全部报名统计口径一致
        filters.append(Registration.status.in_(ACTIVE_STATUSES))
    elif status == "cancelled":
        filters.append(Registration.status == "cancelled")
    else:
        if status not in ACTIVE_STATUSES | {"rejected", "lost", "cancelled"}:
            raise AppError(40003, "报名状态参数不合法")
        if status == "approved":
            filters.append(Registration.status.in_(("approved", "checked_in")))
        else:
            filters.append(Registration.status == status)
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
    stats_rows = await session.execute(
        select(Registration.status, func.count())
        .where(Registration.user_id == user.id)
        .group_by(Registration.status)
    )
    status_counts = {
        status: int(count) for status, count in stats_rows.all()
    }
    stats = {
        # 全部报名只统计有效报名，不含已取消/审核未通过/未中签
        "total": sum(
            status_counts.get(status, 0) for status in ACTIVE_STATUSES
        ),
        "approved": status_counts.get("approved", 0)
        + status_counts.get("checked_in", 0),
        "checkedIn": status_counts.get("checked_in", 0),
    }
    return {
        "list": [registration_list_item_public(item) for item in registrations],
        "page": page,
        "pageSize": page_size,
        "total": total,
        "stats": stats,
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
    data = registration_detail_public(registration)
    if registration.status in ACTIVE_STATUSES:
        result = await session.execute(
            select(Registration)
            .where(
                Registration.activity_id == registration.activity_id,
                Registration.user_id == registration.user_id,
                Registration.status.in_(ACTIVE_STATUSES),
            )
            .order_by(Registration.submitted_at.asc(), Registration.id.asc())
        )
        group = list(result.scalars().all())
        if all(item.id != registration.id for item in group):
            group.append(registration)
    else:
        group = [registration]

    data["groupRegistrations"] = [
        {
            "id": str(item.id),
            "registrationNo": item.registration_no,
            "status": item.status,
            "statusText": STATUS_TEXT.get(item.status, item.status),
            "displayName": item.display_name
            or (item.user.nickname if item.user else None)
            or "未填写姓名",
            "sessionName": item.session.name if item.session else None,
            "formSnapshot": item.form_snapshot,
            "formData": _mask_registration_form_data(item),
            "editFormData": item.form_data
            if item.status in EDITABLE_STATUSES
            else None,
            "canEdit": item.status in EDITABLE_STATUSES,
            "isCurrent": item.id == registration.id,
        }
        for item in group
    ]
    sub_status = await get_subscription_status(
        session, registration.user_id, registration.activity_id
    )
    data.update(sub_status)
    data["remindEnabled"] = bool(registration.activity.remind_enabled)
    data["remindBeforeMinutes"] = int(
        registration.activity.remind_before_minutes or 120
    )
    return data


async def update_registrations_batch(
    session: AsyncSession,
    user: User,
    payload: RegistrationBatchUpdateRequest,
) -> dict[str, Any]:
    parsed_ids: list[int] = []
    for item in payload.items:
        try:
            parsed_ids.append(int(item.registrationId))
        except (TypeError, ValueError) as exc:
            raise AppError(40401, "报名记录不存在") from exc
    deleted_ids: list[int] = []
    for raw_id in payload.deletedIds:
        try:
            deleted_ids.append(int(raw_id))
        except (TypeError, ValueError) as exc:
            raise AppError(40401, "报名记录不存在") from exc
    if len(set(parsed_ids)) != len(parsed_ids):
        raise AppError(40003, "报名记录重复")
    if len(set(deleted_ids)) != len(deleted_ids):
        raise AppError(40003, "报名记录重复")
    if set(parsed_ids) & set(deleted_ids):
        raise AppError(40003, "报名记录重复")

    touched_ids = parsed_ids + deleted_ids
    registrations: dict[int, Registration] = {}
    if touched_ids:
        result = await session.execute(
            select(Registration).where(
                Registration.id.in_(touched_ids),
                Registration.user_id == user.id,
            )
        )
        registrations = {item.id: item for item in result.scalars().all()}
        if len(registrations) != len(touched_ids):
            raise AppError(40401, "报名记录不存在")
    ordered = [registrations[item_id] for item_id in parsed_ids]
    deleted_regs = [registrations[item_id] for item_id in deleted_ids]
    touched_regs = ordered + deleted_regs
    if touched_regs:
        activity_id = touched_regs[0].activity_id
        if any(item.activity_id != activity_id for item in touched_regs):
            raise AppError(40003, "只能同时编辑同一活动的报名")
    else:
        try:
            activity_id = int(payload.activityId)
        except (TypeError, ValueError) as exc:
            raise AppError(40003, "活动参数不合法") from exc

    now = datetime.now()
    for item in ordered:
        if item.status not in EDITABLE_STATUSES:
            raise AppError(42301, "当前报名状态不允许编辑")
    for item in deleted_regs:
        if item.status not in EDITABLE_STATUSES:
            raise AppError(42301, "当前报名状态不允许删除")
        if item.payment and item.payment.status == "paid":
            raise AppError(43003, "退款功能待接入，暂不能删除已支付报名")
        if now > item.activity.signup_end_at:
            raise AppError(42009, "报名已截止，不能删除")

    added_entries = list(payload.added or [])
    activity: Activity | None = None
    if added_entries or deleted_regs:
        activity = await _load_activity_for_update(session, activity_id)
    elif touched_regs:
        activity = touched_regs[0].activity

    new_form: Form | None = None
    session_item: ActivitySession | None = None
    session_id: int | None = None
    if added_entries:
        if activity is None:
            raise AppError(42001, "活动不存在")
        if activity.fee > 0:
            raise AppError(43001, "收费报名支付功能待接入")
        if not (activity.signup_start_at <= now < activity.signup_end_at):
            if now < activity.signup_start_at:
                raise AppError(42002, "报名未开始")
            raise AppError(42003, "报名已截止")
        base = ordered[0] if ordered else (deleted_regs[0] if deleted_regs else None)
        base_session_id = base.session_id if base else None
        session_item = _session_of(
            activity,
            str(base_session_id) if base_session_id is not None else None,
        )
        new_form = await _load_form(session, activity, session_item)
        session_id = session_item.id if session_item else None

    form_ids = {item.form_id for item in ordered}
    forms: dict[int, Form] = {}
    if form_ids:
        forms_result = await session.execute(
            select(Form)
            .options(selectinload(Form.fields))
            .where(Form.id.in_(form_ids))
        )
        forms = {item.id: item for item in forms_result.scalars().all()}

    existing_rows = await session.execute(
        select(Registration.display_name).where(
            Registration.activity_id == activity_id,
            Registration.user_id == user.id,
            Registration.status.in_(ACTIVE_STATUSES),
            ~Registration.id.in_(touched_ids),
        )
    )
    other_names_raw = [row[0] for row in existing_rows.all()]

    max_per_user = (
        int(activity.max_registrations_per_user or 1) if activity else 1
    )
    if added_entries and activity is not None:
        remaining_existing = len(other_names_raw) + len(ordered)
        if remaining_existing + len(added_entries) > max_per_user:
            remain = max_per_user - remaining_existing
            if remain <= 0:
                raise AppError(
                    42015,
                    f"同一微信号本活动最多可报名 {max_per_user} 人，你已达到上限",
                )
            raise AppError(
                42015,
                f"同一微信号本活动最多可报名 {max_per_user} 人，你当前还可报名 {remain} 人",
            )

    def name_key(value: str | None) -> str:
        return (value or "").strip().lower()

    other_name_keys = {
        name_key(name) for name in other_names_raw if name_key(name)
    }
    seen_names = set(other_name_keys)
    prepared: list[dict[str, Any]] = []
    all_phones: list[str] = []
    all_names: list[str] = []
    for index, (item, payload_item) in enumerate(
        zip(ordered, payload.items, strict=False), start=1
    ):
        form = forms.get(item.form_id)
        if form is None:
            raise AppError(42303, "报名表单不存在")
        cleaned = _validate_entry_data(form, payload_item.formData or {})
        phones, names = _contact_values(form, user, cleaned)
        display_name, display_phone = _display_values(form, user, cleaned)
        if not display_phone:
            raise AppError(42011, f"第 {index} 个报名人请填写手机号")
        key = name_key(display_name)
        if key in seen_names:
            if key in other_name_keys:
                raise AppError(
                    42015,
                    f"报名人「{display_name}」在本活动已报名，同一微信号同一活动姓名不能重复",
                )
            raise AppError(
                40003,
                f"第 {index} 个报名人与其他报名人姓名重复，同一微信号同一活动姓名必须不同",
            )
        seen_names.add(key)
        all_phones.extend(phones)
        all_names.extend(names)
        prepared.append(
            {
                "registration": item,
                "cleaned": cleaned,
                "display_name": display_name,
                "display_phone": display_phone,
                "form": form,
            }
        )

    prepared_added: list[dict[str, Any]] = []
    if added_entries and new_form is not None:
        for index, payload_item in enumerate(added_entries, start=1):
            cleaned = _validate_entry_data(new_form, payload_item.formData or {})
            phones, names = _contact_values(new_form, user, cleaned)
            display_name, display_phone = _display_values(new_form, user, cleaned)
            if not display_phone:
                raise AppError(42011, f"第 {index} 个新增报名人请填写手机号")
            key = name_key(display_name)
            if key in seen_names:
                if key in other_name_keys:
                    raise AppError(
                        42015,
                        f"报名人「{display_name}」在本活动已报名，同一微信号同一活动姓名不能重复",
                    )
                raise AppError(
                    40003,
                    f"第 {index} 个新增报名人与其他报名人姓名重复，同一微信号同一活动姓名必须不同",
                )
            seen_names.add(key)
            all_phones.extend(phones)
            all_names.extend(names)
            prepared_added.append(
                {
                    "cleaned": cleaned,
                    "display_name": display_name,
                    "display_phone": display_phone,
                }
            )

    if (prepared or prepared_added) and await match_blacklist(
        session, all_phones, all_names
    ):
        raise AppError(42012, "请联系工作人员报名")

    for entry in prepared:
        registration = entry["registration"]
        form = entry["form"]
        cleaned = entry["cleaned"]
        member_no_snapshot = registration.member_no_snapshot
        for field in form.fields:
            if field.status != 1:
                continue
            value = cleaned.get(field.field_key)
            if not isinstance(value, str) or not value.strip():
                continue
            key = field.field_key.lower()
            if "member" in key or "会员号" in field.label:
                member_no_snapshot = value.strip()
                break
        registration.form_data = cleaned
        registration.display_name = entry["display_name"]
        registration.display_phone = entry["display_phone"]
        registration.member_no_snapshot = member_no_snapshot

    for registration in deleted_regs:
        registration.status = "cancelled"
        registration.cancelled_at = now
        registration.cancel_reason = "用户在编辑报名时删除"
        if registration.payment and registration.payment.status == "unpaid":
            registration.payment.status = "closed"

    created: list[Registration] = []
    if added_entries and new_form is not None and activity is not None:
        await session.flush()
        capacity = session_item.quota if session_item else activity_capacity(activity)
        occupied = await _occupied(session, activity, session_id)
        activity_occupied = await _occupied(session, activity, None)
        if capacity is not None and occupied + len(prepared_added) > capacity:
            raise AppError(42004, "活动名额已满")
        if (
            session_id is not None
            and activity.quota is not None
            and activity_occupied + len(prepared_added) > activity.quota
        ):
            raise AppError(42004, "活动名额已满")
        next_waitlist_no = await _next_waitlist_no(session, activity.id, session_id)
        base_batch_id = base.batch_id if base is not None else None
        if base is not None and base_batch_id is None:
            base_batch_id = next_id()
            base.batch_id = base_batch_id
        batch_id = base_batch_id or next_id()
        if base_batch_id is not None:
            for sibling in touched_regs:
                if sibling.session_id == (base.session_id if base else None):
                    sibling.batch_id = base_batch_id
        for index, item in enumerate(prepared_added, start=1):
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
                    if len(prepared_added) > 1:
                        raise AppError(code, f"名额不足，无法报名第 {index} 人")
                    raise AppError(code, "名额已满")
                status = "waitlisted"
                waitlist_no = next_waitlist_no
                next_waitlist_no += 1
            else:
                status = "pending" if activity.registration_mode == "audit" else "approved"
                waitlist_no = None

            occupies = status in {"pending_payment", "approved", "checked_in"} or (
                status == "pending" and activity.pending_occupies_quota
            )
            if occupies:
                if capacity is not None:
                    occupied += 1
                activity_occupied += 1

            cleaned = item["cleaned"]
            display_name = item["display_name"]
            display_phone = item["display_phone"]
            if not user.phone:
                user.phone = display_phone
            member_no_snapshot = user.member_no
            for field in new_form.fields:
                if field.status != 1:
                    continue
                value = cleaned.get(field.field_key)
                if not isinstance(value, str) or not value.strip():
                    continue
                key = field.field_key.lower()
                if "member" in key or "会员号" in field.label:
                    member_no_snapshot = value.strip()
                    break
            if not user.member_no and member_no_snapshot:
                user.member_no = member_no_snapshot
            registration = Registration(
                id=next_id(),
                registration_no="",
                batch_id=batch_id,
                activity_id=activity.id,
                session_id=session_id,
                user_id=user.id,
                form_id=new_form.id,
                form_snapshot=form_dict(new_form),
                form_data=cleaned,
                member_no_snapshot=member_no_snapshot,
                display_name=display_name,
                display_phone=display_phone,
                status=status,
                waitlist_no=waitlist_no,
                lottery_result="none",
                source="self",
                submit_ip=None,
                submitted_at=now,
            )
            registration.registration_no = (
                f"R{now:%Y%m%d%H%M%S}{str(registration.id)[-6:]}"
            )
            session.add(registration)
            created.append(registration)

    if deleted_regs and activity is not None:
        await session.flush()
        for registration in deleted_regs:
            await promote_one(session, activity, registration.session_id)

    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise AppError(42005, "报名保存失败，请重试") from exc

    remaining_result = await session.execute(
        select(Registration.id)
        .where(
            Registration.activity_id == activity_id,
            Registration.user_id == user.id,
            Registration.status.in_(ACTIVE_STATUSES),
        )
        .order_by(Registration.submitted_at.asc(), Registration.id.asc())
    )
    return {
        "updated": len(prepared),
        "added": [
            {
                "registrationId": str(item.id),
                "registrationNo": item.registration_no,
                "status": item.status,
            }
            for item in created
        ],
        "deleted": len(deleted_regs),
        "remainingRegistrationIds": [
            str(value) for value in remaining_result.scalars().all()
        ],
    }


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
