import json
from collections import Counter
from datetime import datetime
from io import BytesIO
from typing import Any
from urllib.parse import quote

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import AppError
from app.models import Activity, AdminUser, Registration
from app.services.activities import ensure_activity_scope
from app.services.registrations import VALID_STATUSES
from app.services.serializers import (
    STATUS_TEXT,
    activity_capacity,
    mask_id_card,
    mask_phone,
)

MODE_TEXT = {"fcfs": "先到先得", "audit": "审核制", "lottery": "抽签制"}
SOURCE_TEXT = {"self": "本人报名", "admin": "后台代报", "import": "导入"}
PAYMENT_STATUS_TEXT = {
    "none": "无",
    "unpaid": "未支付",
    "paid": "已支付",
    "closed": "已关闭",
    "refunding": "退款中",
    "refunded": "已退款",
}
CHECKIN_STATUS_TEXT = {"unchecked": "未签到", "checked_in": "已签到"}
LOTTERY_TEXT = {"none": "无", "won": "已中签", "lost": "未中签"}
METHOD_TEXT = {"qrcode": "扫码", "location": "定位", "code": "签到码", "manual": "手动"}
FIXED_COLUMN_LABELS = {
    "__seq": "序号",
    "__name": "姓名",
    "__phone": "手机号",
    "registrationNo": "报名编号",
    "sessionName": "场次",
    "status": "报名状态",
    "submittedAt": "提交时间",
    "source": "报名来源",
    "auditRemark": "审核备注",
    "paymentStatus": "支付状态",
    "paymentAmount": "支付金额",
    "paidAt": "支付时间",
    "checkinStatus": "签到状态",
    "checkedInAt": "签到时间",
    "checkinMethod": "签到方式",
    "waitlistNo": "候补序号",
    "lotteryResult": "抽签结果",
    "cancelledAt": "取消时间",
    "cancelReason": "取消原因",
}
COLUMN_WIDTHS = {
    "__seq": 6,
    "__name": 12,
    "__phone": 15,
    "registrationNo": 24,
    "sessionName": 14,
    "status": 12,
    "submittedAt": 18,
    "source": 12,
    "auditRemark": 24,
    "paymentStatus": 12,
    "paymentAmount": 12,
    "paidAt": 18,
    "checkinStatus": 12,
    "checkedInAt": 18,
    "checkinMethod": 12,
    "waitlistNo": 10,
    "lotteryResult": 12,
    "cancelledAt": 18,
    "cancelReason": 24,
}

OCCUPIED_STATUSES = {"pending_payment", "approved", "checked_in"}


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _parse_datetime(value: str | None, end_of_day: bool = False) -> datetime | None:
    if not value or not value.strip():
        return None
    text = value.strip()
    try:
        if len(text) == 10:
            parsed = datetime.fromisoformat(text)
            if end_of_day:
                parsed = parsed.replace(hour=23, minute=59, second=59)
            return parsed
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return parsed.replace(tzinfo=None)
    except ValueError as exc:
        raise AppError(40003, "提交时间参数不合法") from exc


def _snapshot_fields(snapshot: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not isinstance(snapshot, dict):
        return []
    fields = snapshot.get("fields")
    if not isinstance(fields, list):
        return []
    return [field for field in fields if isinstance(field, dict)]


def _display_source_keys(registration: Registration) -> set[str]:
    keys: set[str] = set()
    data = registration.form_data or {}
    name_found = False
    phone_found = False
    for field in _snapshot_fields(registration.form_snapshot):
        if field.get("status") == 0:
            continue
        key = str(field.get("key") or "")
        if not key:
            continue
        value = data.get(key)
        if not isinstance(value, str) or not value.strip():
            continue
        key_lower = key.lower()
        field_type = field.get("type")
        label = str(field.get("label") or "")
        if not phone_found and (
            field_type == "phone"
            or "phone" in key_lower
            or "mobile" in key_lower
        ):
            keys.add(key)
            phone_found = True
        if not name_found and field_type in {"text", "textarea"} and (
            "name" in key_lower or "姓名" in label or "名字" in label
        ):
            keys.add(key)
            name_found = True
        if name_found and phone_found:
            break
    return keys


def _form_fields(registrations: list[Registration]) -> list[dict[str, Any]]:
    excluded: set[str] = set()
    for registration in registrations:
        excluded.update(_display_source_keys(registration))

    fields_by_key: dict[str, dict[str, Any]] = {}
    for registration in registrations:
        snapshot = registration.form_snapshot or {}
        version = int(snapshot.get("version") or 0)
        data = registration.form_data or {}
        fields = _snapshot_fields(snapshot)
        known_keys = set()
        for index, field in enumerate(fields):
            key = str(field.get("key") or "")
            if not key or field.get("type") == "description":
                continue
            known_keys.add(key)
            if key in excluded:
                continue
            item = {
                "key": key,
                "label": field.get("label") or key,
                "type": field.get("type") or "text",
                "options": field.get("options") or [],
                "sort": field.get("sort") if field.get("sort") is not None else index,
                "_order": index,
                "_version": version,
            }
            current = fields_by_key.get(key)
            if current is None or version >= current.get("_version", -1):
                if current is not None:
                    item["_order"] = current["_order"]
                fields_by_key[key] = item
        for key in data:
            if key in known_keys or key in excluded:
                continue
            if key not in fields_by_key:
                fields_by_key[key] = {
                    "key": key,
                    "label": key,
                    "type": "text",
                    "options": [],
                    "sort": len(fields_by_key),
                    "_order": len(fields_by_key),
                    "_version": version,
                }

    ordered = sorted(
        fields_by_key.values(),
        key=lambda item: (item["sort"], item["_order"], item["key"]),
    )
    return [
        {
            "key": item["key"],
            "label": item["label"],
            "type": item["type"],
            "options": item["options"],
            "sort": item["sort"],
        }
        for item in ordered
    ]


def _masked_form_data(
    registration: Registration, unmask: bool
) -> dict[str, Any]:
    data = registration.form_data or {}
    if unmask:
        return dict(data)
    field_types = {
        str(field.get("key")): str(field.get("type") or "")
        for field in _snapshot_fields(registration.form_snapshot)
        if field.get("key")
    }
    masked: dict[str, Any] = {}
    for key, value in data.items():
        key_lower = str(key).lower()
        field_type = field_types.get(str(key), "")
        if (
            field_type == "idcard"
            or "idcard" in key_lower
            or "id_card" in key_lower
        ) and isinstance(value, str):
            masked[key] = mask_id_card(value)
        elif (
            field_type == "phone"
            or "phone" in key_lower
            or "mobile" in key_lower
        ) and isinstance(value, str):
            masked[key] = mask_phone(value)
        else:
            masked[key] = value
    return masked


async def build_registration_report(
    session: AsyncSession,
    admin: AdminUser,
    activity_id: str | int,
    session_id: str | int | None = None,
    status: str | None = None,
    submitted_from: str | None = None,
    submitted_to: str | None = None,
    unmask: bool = False,
) -> dict[str, Any]:
    try:
        parsed_activity_id = int(activity_id)
    except (TypeError, ValueError) as exc:
        raise AppError(40003, "活动ID不合法") from exc

    parsed_session_id: int | None = None
    if session_id is not None and str(session_id).strip():
        try:
            parsed_session_id = int(session_id)
        except (TypeError, ValueError) as exc:
            raise AppError(40003, "场次ID不合法") from exc

    status_filter: set[str] | None = None
    if status:
        status_filter = {item.strip() for item in status.split(",") if item.strip()}
        if not status_filter or not status_filter.issubset(VALID_STATUSES):
            raise AppError(40003, "报名状态参数不合法")

    submitted_from_at = _parse_datetime(submitted_from)
    submitted_to_at = _parse_datetime(submitted_to, end_of_day=True)
    if (
        submitted_from_at is not None
        and submitted_to_at is not None
        and submitted_from_at > submitted_to_at
    ):
        raise AppError(40003, "提交开始时间不能晚于结束时间")

    result = await session.execute(
        select(Activity)
        .options(selectinload(Activity.sessions))
        .where(Activity.id == parsed_activity_id, Activity.deleted_at.is_(None))
    )
    activity = result.scalar_one_or_none()
    if activity is None:
        raise AppError(40401, "活动不存在")
    await ensure_activity_scope(session, admin, activity)

    rows_result = await session.execute(
        select(Registration)
        .options(
            selectinload(Registration.payment),
            selectinload(Registration.checkin),
        )
        .where(Registration.activity_id == activity.id)
    )
    all_registrations = list(rows_result.scalars().all())

    filtered = []
    for registration in all_registrations:
        if parsed_session_id is not None and registration.session_id != parsed_session_id:
            continue
        if status_filter is not None and registration.status not in status_filter:
            continue
        if submitted_from_at is not None and registration.submitted_at < submitted_from_at:
            continue
        if submitted_to_at is not None and registration.submitted_at > submitted_to_at:
            continue
        filtered.append(registration)

    session_order = {
        item.id: index
        for index, item in enumerate(
            sorted(activity.sessions, key=lambda item: (item.sort, item.id))
        )
    }
    filtered.sort(
        key=lambda item: (
            session_order.get(item.session_id, len(session_order)),
            item.submitted_at,
            item.id,
        )
    )

    form_fields = _form_fields(all_registrations)
    form_versions = sorted(
        {
            int((item.form_snapshot or {}).get("version") or 0)
            for item in all_registrations
            if (item.form_snapshot or {}).get("version") is not None
        }
    )

    status_counts = Counter(item.status for item in filtered)
    paid_payments = [
        item.payment
        for item in filtered
        if item.payment is not None and item.payment.status == "paid"
    ]
    checked_in_count = sum(
        1
        for item in filtered
        if item.status == "checked_in" or item.checkin is not None
    )

    occupied_statuses = set(OCCUPIED_STATUSES)
    if activity.pending_occupies_quota:
        occupied_statuses.add("pending")
    occupied_count = sum(
        1 for item in all_registrations if item.status in occupied_statuses
    )
    capacity = activity_capacity(activity)
    remaining = max(capacity - occupied_count, 0) if capacity is not None else None

    report_rows = []
    for item in filtered:
        user = item.user
        payment = item.payment
        checkin = item.checkin
        payment_status = payment.status if payment else "none"
        if item.status == "pending_payment" and payment is None:
            payment_status = "unpaid"
        report_rows.append(
            {
                "id": str(item.id),
                "registrationNo": item.registration_no,
                "displayName": item.display_name
                or (user.real_name if user else None)
                or (user.nickname if user else None)
                or "-",
                "displayPhone": (
                    item.display_phone
                    if unmask
                    else mask_phone(item.display_phone)
                ),
                "memberNo": item.member_no_snapshot
                or (user.member_no if user else None),
                "sessionId": str(item.session_id) if item.session_id is not None else None,
                "sessionName": item.session.name if item.session else None,
                "status": item.status,
                "statusText": STATUS_TEXT.get(item.status, item.status),
                "source": item.source,
                "submittedAt": _dt(item.submitted_at),
                "auditRemark": item.audit_remark,
                "auditedAt": _dt(item.audited_at),
                "paymentStatus": payment_status,
                "paymentAmount": payment.amount if payment else None,
                "paidAt": _dt(payment.paid_at) if payment else None,
                "checkinStatus": (
                    "checked_in"
                    if item.status == "checked_in" or checkin is not None
                    else "unchecked"
                ),
                "checkedInAt": _dt(checkin.checked_in_at) if checkin else None,
                "checkinMethod": checkin.method if checkin else None,
                "waitlistNo": item.waitlist_no,
                "lotteryResult": item.lottery_result,
                "cancelledAt": _dt(item.cancelled_at),
                "cancelReason": item.cancel_reason,
                "formVersion": (item.form_snapshot or {}).get("version"),
                "formData": _masked_form_data(item, unmask),
            }
        )

    sessions = [
        {
            "id": str(item.id),
            "name": item.name,
            "startAt": _dt(item.start_at),
            "endAt": _dt(item.end_at),
            "locationName": item.location_name,
            "sort": item.sort,
            "status": item.status,
        }
        for item in sorted(activity.sessions, key=lambda item: (item.sort, item.id))
    ]

    return {
        "activity": {
            "id": str(activity.id),
            "title": activity.title,
            "subtitle": activity.subtitle,
            "categoryName": activity.category.name if activity.category else None,
            "startAt": _dt(activity.start_at),
            "endAt": _dt(activity.end_at),
            "signupStartAt": _dt(activity.signup_start_at),
            "signupEndAt": _dt(activity.signup_end_at),
            "locationName": activity.location_name,
            "registrationMode": activity.registration_mode,
            "fee": activity.fee,
            "quota": capacity,
            "occupiedCount": occupied_count,
            "remaining": remaining,
            "waitlistEnabled": bool(activity.waitlist_enabled),
            "checkinEnabled": bool(activity.checkin_enabled),
            "hasSessions": bool(activity.sessions),
            "sessions": sessions,
            "formVersions": form_versions,
        },
        "summary": {
            "total": len(filtered),
            "statusCounts": dict(status_counts),
            "checkedInCount": checked_in_count,
            "paidCount": len(paid_payments),
            "paidAmount": sum(item.amount for item in paid_payments),
            "refundedAmount": sum(
                int(getattr(item, "refunded_amount", 0) or 0)
                for item in paid_payments
            ),
        },
        "formFields": form_fields,
        "rows": report_rows,
        "generatedAt": datetime.now().isoformat(timespec="seconds"),
        "generatedBy": admin.real_name or admin.username,
    }


def _format_report_datetime(value: str | None) -> str:
    if not value:
        return "-"
    return value.replace("T", " ")[:16]


def _option_label(field: dict[str, Any], value: Any) -> str:
    options = field.get("options") or []
    for option in options:
        if isinstance(option, dict) and str(option.get("value")) == str(value):
            return str(option.get("label") if option.get("label") is not None else value)
    return str(value)


def _format_form_value(value: Any, field: dict[str, Any]) -> str:
    if value is None or value == "" or value == []:
        return "-"
    field_type = field.get("type") or "text"
    if isinstance(value, list):
        if field_type in {"image", "file"}:
            return f"{len(value)} 个文件" if value else "-"
        return " / ".join(_option_label(field, item) for item in value) or "-"
    if isinstance(value, bool):
        return "是" if value else "否"
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)
    if field_type in {"image", "file"}:
        return "已上传"
    return _option_label(field, value)


def _report_column_label(
    key: str, form_field_map: dict[str, dict[str, Any]]
) -> str:
    if key.startswith("form:"):
        field = form_field_map.get(key[5:])
        return str(field.get("label") if field else key[5:])
    return FIXED_COLUMN_LABELS.get(key, key)


def _report_column_value(
    key: str,
    row: dict[str, Any],
    index: int,
    form_field_map: dict[str, dict[str, Any]],
) -> Any:
    if key == "__seq":
        return index + 1
    if key == "__name":
        return row.get("displayName") or "-"
    if key == "__phone":
        return row.get("displayPhone") or "-"
    if key == "registrationNo":
        return row.get("registrationNo") or "-"
    if key == "sessionName":
        return row.get("sessionName") or "-"
    if key == "status":
        return row.get("statusText") or STATUS_TEXT.get(row.get("status"), row.get("status"))
    if key == "submittedAt":
        return _format_report_datetime(row.get("submittedAt"))
    if key == "source":
        return SOURCE_TEXT.get(row.get("source"), row.get("source") or "-")
    if key == "auditRemark":
        return row.get("auditRemark") or "-"
    if key == "paymentStatus":
        return PAYMENT_STATUS_TEXT.get(row.get("paymentStatus"), row.get("paymentStatus") or "-")
    if key == "paymentAmount":
        amount = row.get("paymentAmount")
        return "-" if amount is None else f"¥{amount / 100:.2f}"
    if key == "paidAt":
        return _format_report_datetime(row.get("paidAt"))
    if key == "checkinStatus":
        return CHECKIN_STATUS_TEXT.get(row.get("checkinStatus"), row.get("checkinStatus") or "-")
    if key == "checkedInAt":
        return _format_report_datetime(row.get("checkedInAt"))
    if key == "checkinMethod":
        method = row.get("checkinMethod")
        return METHOD_TEXT.get(method, method) if method else "-"
    if key == "waitlistNo":
        return row.get("waitlistNo") if row.get("waitlistNo") is not None else "-"
    if key == "lotteryResult":
        return LOTTERY_TEXT.get(row.get("lotteryResult"), row.get("lotteryResult") or "-")
    if key == "cancelledAt":
        return _format_report_datetime(row.get("cancelledAt"))
    if key == "cancelReason":
        return row.get("cancelReason") or "-"
    if key.startswith("form:"):
        field_key = key[5:]
        field = form_field_map.get(field_key)
        if field is None:
            return "-"
        return _format_form_value((row.get("formData") or {}).get(field_key), field)
    return "-"


def _parse_report_columns(
    columns: str | None, form_fields: list[dict[str, Any]]
) -> list[str]:
    keys = [item.strip() for item in (columns or "").split(",") if item.strip()]
    if not keys:
        raise AppError(40003, "请选择需要导出的报表列")
    field_keys = {str(field.get("key")) for field in form_fields}
    valid_keys = set(FIXED_COLUMN_LABELS) | {f"form:{key}" for key in field_keys}
    deduped: list[str] = []
    for key in keys:
        if key not in valid_keys:
            raise AppError(40003, f"报表列不合法：{key}")
        if key not in deduped:
            deduped.append(key)
    return deduped


def _report_summary_text(report_data: dict[str, Any]) -> str:
    summary = report_data["summary"]
    activity = report_data["activity"]
    counts = summary.get("statusCounts") or {}
    parts = [
        f"总报名：{summary.get('total', 0)}",
        f"待审核：{counts.get('pending', 0)}",
    ]
    if activity.get("fee", 0) > 0 or counts.get("pending_payment", 0) > 0:
        parts.append(f"待支付：{counts.get('pending_payment', 0)}")
    parts.append(f"报名成功：{counts.get('approved', 0)}")
    if activity.get("waitlistEnabled") or counts.get("waitlisted", 0) > 0:
        parts.append(f"候补中：{counts.get('waitlisted', 0)}")
    parts.append(f"已拒绝：{counts.get('rejected', 0)}")
    if activity.get("registrationMode") == "lottery" or counts.get("entered", 0) > 0:
        parts.append(f"待抽签：{counts.get('entered', 0)}")
    if activity.get("registrationMode") == "lottery" or counts.get("lost", 0) > 0:
        parts.append(f"未中签：{counts.get('lost', 0)}")
    parts.append(f"已取消：{counts.get('cancelled', 0)}")
    if activity.get("checkinEnabled") or summary.get("checkedInCount", 0) > 0:
        parts.append(f"已签到：{summary.get('checkedInCount', 0)}")
    if activity.get("fee", 0) > 0:
        parts.append(f"已支付金额：¥{summary.get('paidAmount', 0) / 100:.2f}")
    return "    ".join(parts)


def _report_meta_lines(
    report_data: dict[str, Any],
    session_id: str | int | None,
    status: str | None,
    submitted_from: str | None,
    submitted_to: str | None,
) -> list[str]:
    activity = report_data["activity"]
    session_name = "全部场次"
    if session_id is not None and str(session_id).strip():
        for item in activity.get("sessions") or []:
            if str(item.get("id")) == str(session_id):
                session_name = item.get("name") or "-"
                break
    status_text = "全部状态"
    if status:
        status_text = "、".join(
            STATUS_TEXT.get(item, item)
            for item in [part.strip() for part in status.split(",") if part.strip()]
        )
    submitted_text = "全部时间"
    if submitted_from or submitted_to:
        submitted_text = (
            f"{_format_report_datetime(submitted_from)} ~ "
            f"{_format_report_datetime(submitted_to)}"
        )
    versions = activity.get("formVersions") or []
    version_text = " / ".join(f"v{item}" for item in versions) or "-"
    quota = activity.get("quota")
    remaining = activity.get("remaining")
    quota_text = "不限" if quota is None else str(quota)
    remaining_text = "不限" if remaining is None else str(remaining)
    return [
        f"活动时间：{_format_report_datetime(activity.get('startAt'))} 至 "
        f"{_format_report_datetime(activity.get('endAt'))}    "
        f"报名时间：{_format_report_datetime(activity.get('signupStartAt'))} 至 "
        f"{_format_report_datetime(activity.get('signupEndAt'))}",
        f"活动地点：{activity.get('locationName') or '-'}    "
        f"报名模式：{MODE_TEXT.get(activity.get('registrationMode'), activity.get('registrationMode'))}",
        f"总名额：{quota_text}    已占用：{activity.get('occupiedCount', 0)}    "
        f"剩余：{remaining_text}",
        f"当前场次：{session_name}    当前状态：{status_text}    提交时间：{submitted_text}",
        f"表单版本：{version_text}    生成时间："
        f"{_format_report_datetime(report_data.get('generatedAt'))}    "
        f"生成人：{report_data.get('generatedBy') or '-'}",
    ]


def _build_report_workbook(
    report_data: dict[str, Any],
    columns: list[str],
    session_id: str | int | None,
    status: str | None,
    submitted_from: str | None,
    submitted_to: str | None,
) -> BytesIO:
    form_field_map = {
        str(field.get("key")): field
        for field in report_data.get("formFields") or []
    }
    workbook = Workbook()
    sheet = workbook.active
    safe_title = "".join(
        "_" if char in r'[]:*?/\\' else char for char in str(report_data["activity"]["title"])
    )[:31]
    sheet.title = safe_title or "报名报表"
    sheet.sheet_view.showGridLines = False

    column_count = len(columns)
    last_column = get_column_letter(column_count)
    thin = Side(style="thin", color="D9E2EC")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    header_fill = PatternFill("solid", fgColor="409EFF")
    header_font = Font(name="Microsoft YaHei", size=10, bold=True, color="FFFFFF")
    title_font = Font(name="Microsoft YaHei", size=16, bold=True, color="1F2329")
    meta_font = Font(name="Microsoft YaHei", size=10, color="303133")
    data_font = Font(name="Microsoft YaHei", size=9, color="303133")
    wrap = Alignment(vertical="center", wrap_text=True)

    sheet.merge_cells(start_row=1, start_column=1, end_row=1, end_column=column_count)
    title_cell = sheet.cell(row=1, column=1, value=f"{report_data['activity']['title']} 活动报名表")
    title_cell.font = title_font
    title_cell.alignment = Alignment(horizontal="center", vertical="center")
    sheet.row_dimensions[1].height = 30

    row_index = 2
    subtitle = report_data["activity"].get("subtitle")
    if subtitle:
        sheet.merge_cells(
            start_row=row_index, start_column=1, end_row=row_index, end_column=column_count
        )
        cell = sheet.cell(row=row_index, column=1, value=subtitle)
        cell.font = Font(name="Microsoft YaHei", size=10, color="6B7078")
        cell.alignment = Alignment(horizontal="center", vertical="center")
        row_index += 1

    for line in _report_meta_lines(
        report_data, session_id, status, submitted_from, submitted_to
    ):
        sheet.merge_cells(
            start_row=row_index, start_column=1, end_row=row_index, end_column=column_count
        )
        cell = sheet.cell(row=row_index, column=1, value=line)
        cell.font = meta_font
        cell.alignment = Alignment(vertical="center", wrap_text=True)
        row_index += 1

    sheet.merge_cells(
        start_row=row_index, start_column=1, end_row=row_index, end_column=column_count
    )
    summary_cell = sheet.cell(row=row_index, column=1, value=_report_summary_text(report_data))
    summary_cell.font = Font(name="Microsoft YaHei", size=10, bold=True, color="1F5FA8")
    summary_cell.fill = PatternFill("solid", fgColor="EAF4FF")
    summary_cell.alignment = Alignment(vertical="center", wrap_text=True)
    row_index += 2

    header_row = row_index
    for column_index, key in enumerate(columns, start=1):
        cell = sheet.cell(
            row=header_row,
            column=column_index,
            value=_report_column_label(key, form_field_map),
        )
        cell.font = header_font
        cell.fill = header_fill
        cell.border = border
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        width = COLUMN_WIDTHS.get(key, 20)
        sheet.column_dimensions[get_column_letter(column_index)].width = width
    sheet.row_dimensions[header_row].height = 24

    rows = report_data.get("rows") or []
    if not rows:
        data_row = header_row + 1
        sheet.merge_cells(
            start_row=data_row, start_column=1, end_row=data_row, end_column=column_count
        )
        cell = sheet.cell(row=data_row, column=1, value="该活动暂无报名记录")
        cell.font = data_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border
    else:
        for row_offset, row in enumerate(rows, start=1):
            excel_row = header_row + row_offset
            for column_index, key in enumerate(columns, start=1):
                cell = sheet.cell(
                    row=excel_row,
                    column=column_index,
                    value=_report_column_value(
                        key, row, row_offset - 1, form_field_map
                    ),
                )
                cell.font = data_font
                cell.border = border
                cell.alignment = wrap
                if row_offset % 2 == 0:
                    cell.fill = PatternFill("solid", fgColor="F7FBFF")

    signature_row = header_row + max(len(rows), 1) + 2
    sheet.merge_cells(
        start_row=signature_row, start_column=1, end_row=signature_row, end_column=column_count
    )
    signature_cell = sheet.cell(
        row=signature_row,
        column=1,
        value="制表人：________________    审核人：________________    日期：________________",
    )
    signature_cell.font = meta_font
    signature_cell.alignment = Alignment(vertical="center")

    sheet.freeze_panes = f"A{header_row + 1}"
    sheet.auto_filter.ref = f"A{header_row}:{last_column}{header_row}"
    sheet.print_title_rows = f"{header_row}:{header_row}"
    sheet.page_setup.orientation = sheet.ORIENTATION_LANDSCAPE
    sheet.page_setup.paperSize = sheet.PAPERSIZE_A4
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.page_margins.left = 0.3
    sheet.page_margins.right = 0.3
    sheet.page_margins.top = 0.4
    sheet.page_margins.bottom = 0.4
    sheet.oddFooter.center.text = "第 &P 页 / 共 &N 页"
    sheet.oddFooter.center.size = 9

    stream = BytesIO()
    workbook.save(stream)
    stream.seek(0)
    return stream


async def build_registration_report_export(
    session: AsyncSession,
    admin: AdminUser,
    activity_id: str | int,
    columns: str | None,
    session_id: str | int | None = None,
    status: str | None = None,
    submitted_from: str | None = None,
    submitted_to: str | None = None,
    unmask: bool = False,
) -> tuple[bytes, str]:
    report_data = await build_registration_report(
        session,
        admin,
        activity_id=activity_id,
        session_id=session_id,
        status=status,
        submitted_from=submitted_from,
        submitted_to=submitted_to,
        unmask=unmask,
    )
    selected_columns = _parse_report_columns(columns, report_data.get("formFields") or [])
    stream = _build_report_workbook(
        report_data,
        selected_columns,
        session_id,
        status,
        submitted_from,
        submitted_to,
    )
    title = str(report_data["activity"]["title"])
    safe_title = "".join(
        "_" if char in r'\/:*?"<>|' else char for char in title
    ).strip() or "活动"
    filename = f"{safe_title}-报名报表-{datetime.now():%Y%m%d%H%M%S}.xlsx"
    return stream.getvalue(), filename


def content_disposition(filename: str) -> str:
    fallback = "registration-report.xlsx"
    return (
        f'attachment; filename="{fallback}"; '
        f"filename*=UTF-8''{quote(filename)}"
    )
