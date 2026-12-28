from datetime import datetime, timedelta
from hashlib import md5
from typing import Any

from app.core.constants import DEFAULT_REGISTRATION_NOTICE
from app.models import Activity, ActivitySession, Form, Registration, User
from app.services.serializers import (
    STATUS_TEXT,
    activity_capacity,
    display_status,
    mask_form_data,
    mask_id_card,
    mask_member_no,
    mask_phone,
)

ACTIVE_STATUSES = {"pending", "entered", "waitlisted", "pending_payment", "approved", "checked_in"}
EDITABLE_STATUSES = {"pending", "entered", "waitlisted", "pending_payment", "approved"}
CANCELABLE_STATUSES = {"pending", "waitlisted", "pending_payment", "approved"}


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _sid(value: int | None) -> str | None:
    return str(value) if value is not None else None


def server_time() -> str:
    return datetime.now().isoformat()


def _tags(activity: Activity, counts: dict[str, int], now: datetime) -> list[str]:
    tags: list[str] = []
    if activity.view_count >= 100:
        tags.append("热门")
    if (
        activity.signup_start_at <= now < activity.signup_end_at
        and activity.signup_end_at - now <= timedelta(days=1)
    ):
        tags.append("即将截止")
    capacity = activity_capacity(activity)
    if capacity is not None and counts.get("approvedCount", 0) >= capacity:
        tags.append("名额已满")
    return tags


def activity_card(activity: Activity, counts: dict[str, int]) -> dict[str, Any]:
    capacity = activity_capacity(activity)
    approved = counts.get("approvedCount", 0)
    remaining = max(capacity - approved, 0) if capacity is not None else None
    now = datetime.now()
    return {
        "id": _sid(activity.id),
        "title": activity.title,
        "summary": activity.summary,
        "coverUrl": activity.cover_url,
        "categoryId": _sid(activity.category_id),
        "categoryName": activity.category.name if activity.category else None,
        "startAt": _dt(activity.start_at),
        "endAt": _dt(activity.end_at),
        "signupEndAt": _dt(activity.signup_end_at),
        "locationName": activity.location_name,
        "organizer": activity.organizer,
        "fee": activity.fee,
        "quota": capacity,
        "approvedCount": approved,
        "remaining": remaining,
        "displayStatus": display_status(activity, counts),
        "maxRegistrationsPerUser": int(activity.max_registrations_per_user or 1),
        "tags": _tags(activity, counts, now),
        "requireMemberNo": False,
        "hasSessions": bool(activity.sessions),
        # 小程序列表用该字段渲染报名规则文案
        "registrationMode": activity.registration_mode,
    }


def session_public(
    session: ActivitySession,
    counts: dict[str, int],
    waitlist_enabled: bool,
    signup_end_at: datetime,
) -> dict[str, Any]:
    approved = counts.get("approvedCount", 0)
    remaining = max(session.quota - approved, 0)
    if session.status == 0 or datetime.now() >= signup_end_at:
        registration_status = "closed"
    elif remaining > 0:
        registration_status = "available"
    elif waitlist_enabled:
        registration_status = "waitlist"
    else:
        registration_status = "full"
    return {
        "id": _sid(session.id),
        "name": session.name,
        "startAt": _dt(session.start_at),
        "endAt": _dt(session.end_at),
        "locationName": session.location_name or "",
        "address": session.address,
        "latitude": float(session.latitude) if session.latitude is not None else None,
        "longitude": float(session.longitude) if session.longitude is not None else None,
        "coordinateSystem": "gcj02",
        "quota": session.quota,
        "approvedCount": approved,
        "remaining": remaining,
        "registrationStatus": registration_status,
        "formId": _sid(session.form_id),
    }


def registration_summary(registration: Registration) -> dict[str, Any]:
    return {
        "id": _sid(registration.id),
        "registrationNo": registration.registration_no,
        "status": registration.status,
        "statusText": STATUS_TEXT.get(registration.status, registration.status),
        "sessionId": _sid(registration.session_id),
        "needPay": registration.status == "pending_payment",
        "canCancel": (
            registration.status in CANCELABLE_STATUSES
            and datetime.now() <= registration.activity.signup_end_at
        ),
        "checkedIn": registration.status == "checked_in" or registration.checkin is not None,
    }


def activity_detail_public(
    activity: Activity,
    counts: dict[str, int],
    session_counts: dict[int, dict[str, int]],
    form: Form | None,
    my_registration: Registration | None,
) -> dict[str, Any]:
    data = activity_card(activity, counts)
    data.update(
        {
            "subtitle": activity.subtitle,
            "images": activity.image_urls or [],
            "category": {
                "id": _sid(activity.category_id),
                "name": activity.category.name if activity.category else None,
            },
            "summary": activity.summary,
            "content": activity.content,
            "organizer": activity.organizer,
            "contact": (
                {"name": activity.contact_name, "phone": activity.contact_phone}
                if activity.contact_name or activity.contact_phone
                else None
            ),
            "signupStartAt": _dt(activity.signup_start_at),
            "location": {
                "name": activity.location_name,
                "address": activity.address,
                "latitude": float(activity.latitude)
                if activity.latitude is not None
                else None,
                "longitude": float(activity.longitude)
                if activity.longitude is not None
                else None,
                "coordinateSystem": "gcj02",
            },
            "sessions": [
                session_public(
                    item,
                    session_counts.get(item.id, {}),
                    bool(activity.waitlist_enabled),
                    activity.signup_end_at,
                )
                for item in activity.sessions
                if item.status == 1
            ],
            "registrationRule": {
                "mode": activity.registration_mode,
                "waitlistEnabled": bool(activity.waitlist_enabled),
                "requireMemberNo": False,
                "fee": activity.fee,
                "paymentTimeoutMinutes": activity.payment_timeout_minutes,
                "refundPolicy": activity.refund_policy,
            },
            "checkin": {
                "enabled": bool(activity.checkin_enabled),
                "methods": activity.checkin_methods or [],
                "beforeMinutes": activity.checkin_before_minutes,
                "afterMinutes": activity.checkin_after_minutes,
                "radius": activity.checkin_radius,
            },
            "formId": _sid(activity.form_id),
            "registrationNotice": activity.registration_notice
            or DEFAULT_REGISTRATION_NOTICE,
            "viewCount": activity.view_count,
            "share": {
                "title": activity.share_title or activity.title,
                "imageUrl": (
                    "/api/v1/activities/"
                    + str(activity.id)
                    + "/share-cover?v="
                    + md5((activity.cover_url or "").encode("utf-8")).hexdigest()[:8]
                    if activity.cover_url
                    else activity.share_image_url
                ),
            },
            "myRegistration": (
                registration_summary(my_registration) if my_registration else None
            ),
            "serverTime": server_time(),
        }
    )
    return data


def form_schema(form: Form, activity: Activity, user: User | None) -> dict[str, Any]:
    fields = [
        {
            "key": field.field_key,
            "type": field.type,
            "label": field.label,
            "placeholder": field.placeholder,
            "required": bool(field.required),
            "options": field.options,
            "defaultValue": field.default_value,
            "validation": field.validation,
            "helpText": field.help_text,
            "sort": field.sort,
            "conditional": field.conditional,
            # 小程序用 status 过滤停用字段
            "status": field.status,
        }
        for field in form.fields
        if field.status == 1
    ]
    return {
        "formId": _sid(form.id),
        "version": form.version,
        "title": form.title,
        "description": form.description,
        "fields": fields,
        "prefill": {
            "nickname": user.nickname if user else None,
            "phone": user.phone if user else None,
            "realName": user.real_name if user else None,
            "memberNo": user.member_no if user else None,
        },
        "memberNoRequired": False,
        "agreementRequired": True,
    }


def registration_list_item_public(registration: Registration) -> dict[str, Any]:
    return {
        "id": _sid(registration.id),
        "registrationNo": registration.registration_no,
        "status": registration.status,
        "statusText": STATUS_TEXT.get(registration.status, registration.status),
        "activityId": _sid(registration.activity_id),
        "sessionId": _sid(registration.session_id),
        "activity": {
            "id": _sid(registration.activity.id),
            "title": registration.activity.title,
            "coverUrl": registration.activity.cover_url,
            "startAt": _dt(registration.activity.start_at),
            "endAt": _dt(registration.activity.end_at),
            "locationName": registration.activity.location_name,
        },
        "session": (
            {
                "id": _sid(registration.session.id),
                "name": registration.session.name,
                "startAt": _dt(registration.session.start_at),
                "endAt": _dt(registration.session.end_at),
            }
            if registration.session
            else None
        ),
        "createdAt": _dt(registration.created_at),
        "submittedAt": _dt(registration.submitted_at),
        "needPay": registration.status == "pending_payment",
        "canCancel": (
            registration.status in CANCELABLE_STATUSES
            and datetime.now() <= registration.activity.signup_end_at
        ),
        "checkedIn": registration.status == "checked_in"
        or registration.checkin is not None,
    }


def _timeline(registration: Registration) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = [
        {
            "status": "submitted",
            "statusText": "已提交",
            "at": _dt(registration.submitted_at),
        }
    ]
    for record in registration.audits:
        items.append(
            {
                "status": record.action,
                "statusText": "审核通过" if record.action == "approve" else "审核拒绝",
                "at": _dt(record.created_at),
            }
        )
    if registration.cancelled_at:
        items.append(
            {
                "status": "cancelled",
                "statusText": "已取消",
                "at": _dt(registration.cancelled_at),
            }
        )
    if registration.checkin:
        items.append(
            {
                "status": "checked_in",
                "statusText": "已签到",
                "at": _dt(registration.checkin.checked_in_at),
            }
        )
    return sorted(items, key=lambda item: item["at"] or "")


def _mask_registration_form_data(registration: Registration) -> dict[str, Any]:
    data = registration.form_data or {}
    field_types = {
        str(field.get("key")): field.get("type")
        for field in (registration.form_snapshot or {}).get("fields", [])
        if isinstance(field, dict)
    }
    masked: dict[str, Any] = {}
    for key, value in data.items():
        field_type = field_types.get(str(key))
        if field_type == "phone" and isinstance(value, str):
            masked[key] = mask_phone(value)
        elif field_type == "idcard" and isinstance(value, str):
            masked[key] = mask_id_card(value)
        else:
            masked[key] = mask_form_data({str(key): value})[str(key)]
    return masked


def submit_display_for(activity: Activity, status: str | None) -> dict[str, Any] | None:
    """按展示时机和报名状态判断当前用户是否可查看提交后展示内容。"""
    if status is None:
        return None
    timing = getattr(activity, "submit_display_timing", None) or "after_submit"
    if timing == "after_approved":
        if status not in {"approved", "checked_in"}:
            return None
    elif status == "cancelled":
        return None
    content = (getattr(activity, "submit_display_content", None) or "").strip()
    images = getattr(activity, "submit_display_images", None) or []
    if not content and not images:
        return None
    return {
        "timing": timing,
        "content": content or None,
        "images": images,
    }


def registration_detail_public(registration: Registration) -> dict[str, Any]:
    data = registration_list_item_public(registration)
    data.update(
        {
            "session": (
                {
                    "id": _sid(registration.session.id),
                    "name": registration.session.name,
                    "startAt": _dt(registration.session.start_at),
                    "endAt": _dt(registration.session.end_at),
                    "locationName": registration.session.location_name,
                }
                if registration.session
                else None
            ),
            # 小程序报名详情用快照渲染字段标签
            "formSnapshot": registration.form_snapshot,
            "formData": _mask_registration_form_data(registration),
            "memberNo": mask_member_no(registration.member_no_snapshot),
            "auditRemark": registration.audit_remark,
            "payment": None,
            "checkin": {
                "enabled": bool(registration.activity.checkin_enabled),
                "checkedIn": registration.checkin is not None
                or registration.status == "checked_in",
                "checkedInAt": _dt(registration.checkin.checked_in_at)
                if registration.checkin
                else None,
                "ticket": None,
                "ticketExpireAt": None,
            },
            "timeline": _timeline(registration),
            "cancelDeadline": _dt(registration.activity.signup_end_at),
            "updatedAt": _dt(registration.updated_at),
            "afterSubmitDisplay": submit_display_for(
                registration.activity, registration.status
            ),
            "canEdit": registration.status in EDITABLE_STATUSES,
            "maxRegistrationsPerUser": int(
                registration.activity.max_registrations_per_user or 1
            ),
            "serverTime": server_time(),
        }
    )
    return data
