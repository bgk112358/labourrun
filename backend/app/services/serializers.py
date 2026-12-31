from datetime import datetime
from typing import Any

from app.core.constants import DEFAULT_REGISTRATION_NOTICE
from app.models import Activity, ActivitySession, AuditRecord, CheckIn, Form, FormField, Registration

STATUS_TEXT = {
    "pending": "待审核",
    "entered": "待抽签",
    "waitlisted": "候补中",
    "pending_payment": "待支付",
    "approved": "报名成功",
    "rejected": "审核未通过",
    "lost": "未中签",
    "cancelled": "已取消",
    "checked_in": "已签到",
}


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _sid(value: int | None) -> str | None:
    return str(value) if value is not None else None


def mask_phone(value: str | None) -> str | None:
    if not value:
        return None
    if len(value) >= 7:
        return f"{value[:3]}****{value[-4:]}"
    return value


def mask_member_no(value: str | None) -> str | None:
    if not value:
        return None
    if len(value) >= 4:
        return f"{value[:2]}****{value[-2:]}"
    return value


def mask_id_card(value: str | None) -> str | None:
    if not value:
        return None
    if len(value) >= 10:
        return f"{value[:6]}********{value[-4:]}"
    return value


def mask_form_data(
    data: dict[str, Any] | None, *, mask_phone_fields: bool = True
) -> dict[str, Any] | None:
    if not data:
        return data
    masked: dict[str, Any] = {}
    for key, value in data.items():
        if not isinstance(value, str):
            masked[key] = value
        elif any(token in key.lower() for token in ("idcard", "id_card")):
            masked[key] = mask_id_card(value)
        elif any(token in key.lower() for token in ("phone", "mobile")):
            masked[key] = mask_phone(value) if mask_phone_fields else value
        else:
            masked[key] = value
    return masked


def category_dict(category) -> dict[str, Any]:
    return {"id": _sid(category.id), "name": category.name}


ADMIN_STATUS_TEXT = {
    "preparing": "准备中",
    "pending_publish": "待发布",
    "published": "已发布",
    "registration": "报名中",
    "signup_closed": "截止报名",
    "ongoing": "进行中",
    "finished": "已结束",
    "frozen": "已冻结",
    "offline": "已下架",
    "cancelled": "已取消",
}


def admin_activity_status(
    activity: Activity,
    form_status: str | None = None,
    now: datetime | None = None,
) -> str:
    if activity.status == "draft":
        return "pending_publish" if form_status == "published" else "preparing"
    if activity.status != "published":
        return activity.status
    now = now or datetime.now()
    if now < activity.signup_start_at:
        return "published"
    if now < activity.signup_end_at:
        return "registration"
    if now < activity.start_at:
        return "signup_closed"
    if now < activity.end_at:
        return "ongoing"
    return "finished"


def activity_capacity(activity: Activity) -> int | None:
    if activity.quota is not None:
        return activity.quota
    enabled = [session for session in activity.sessions if session.status == 1]
    if enabled:
        return sum(session.quota for session in enabled)
    return None


def display_status(activity: Activity, counts: dict[str, int]) -> str:
    if activity.status in {"draft", "offline", "cancelled"}:
        return activity.status

    now = datetime.now()
    if now < activity.signup_start_at:
        return "not_started"
    if now < activity.signup_end_at:
        capacity = activity_capacity(activity)
        full = capacity is not None and counts.get("approvedCount", 0) >= capacity
        if full and activity.registration_mode != "lottery":
            return "waitlist_available" if activity.waitlist_enabled else "full"
        return "signup_open"
    if now < activity.start_at:
        return "signup_closed"
    if now < activity.end_at:
        return "ongoing"
    return "finished"


def session_dict(
    session: ActivitySession,
    counts: dict[str, int] | None = None,
    waitlist_enabled: bool = False,
) -> dict[str, Any]:
    counts = counts or {}
    approved = counts.get("approvedCount", 0)
    remaining = max(session.quota - approved, 0)
    if session.status == 0:
        registration_status = "closed"
    elif remaining > 0:
        registration_status = "available"
    elif waitlist_enabled:
        registration_status = "waitlist"
    else:
        registration_status = "full"

    return {
        "id": _sid(session.id),
        "activityId": _sid(session.activity_id),
        "name": session.name,
        "startAt": _dt(session.start_at),
        "endAt": _dt(session.end_at),
        "locationName": session.location_name,
        "address": session.address,
        "latitude": float(session.latitude) if session.latitude is not None else None,
        "longitude": float(session.longitude) if session.longitude is not None else None,
        "coordinateSystem": "gcj02",
        "quota": session.quota,
        "approvedCount": approved,
        "remaining": remaining,
        "sort": session.sort,
        "status": session.status,
        "formId": _sid(session.form_id),
        "registrationStatus": registration_status,
    }


def activity_list_item(
    activity: Activity,
    counts: dict[str, int] | None = None,
    form_status: str | None = None,
) -> dict[str, Any]:
    counts = counts or {}
    capacity = activity_capacity(activity)
    approved = counts.get("approvedCount", 0)
    remaining = max(capacity - approved, 0) if capacity is not None else None
    admin_status = admin_activity_status(activity, form_status)

    return {
        "id": _sid(activity.id),
        "title": activity.title,
        "coverUrl": activity.cover_url,
        "category": category_dict(activity.category),
        "status": activity.status,
        "adminStatus": admin_status,
        "adminStatusText": ADMIN_STATUS_TEXT.get(admin_status, admin_status),
        "displayStatus": display_status(activity, counts),
        "registrationMode": activity.registration_mode,
        "fee": activity.fee,
        "quota": capacity,
        "approvedCount": approved,
        "remaining": remaining,
        "signupStartAt": _dt(activity.signup_start_at),
        "signupEndAt": _dt(activity.signup_end_at),
        "startAt": _dt(activity.start_at),
        "endAt": _dt(activity.end_at),
        "locationName": activity.location_name,
        "hasSessions": bool(activity.sessions),
        "sessionCount": len(activity.sessions),
        "requireMemberNo": False,
        "submitListVisibility": activity.submit_list_visibility or "hidden",
        "maxRegistrationsPerUser": int(activity.max_registrations_per_user or 1),
        "publishedAt": _dt(activity.published_at),
        "createdBy": {
            "id": _sid(activity.creator.id),
            "name": activity.creator.real_name or activity.creator.username,
        },
        "createdAt": _dt(activity.created_at),
        "updatedAt": _dt(activity.updated_at),
    }


def activity_detail(
    activity: Activity,
    counts: dict[str, int],
    form_summary: dict[str, Any] | None,
    session_counts: dict[int, dict[str, int]] | None = None,
    has_registrations: bool = False,
) -> dict[str, Any]:
    session_counts = session_counts or {}
    data = activity_list_item(
        activity,
        counts,
        form_status=(form_summary or {}).get("status"),
    )
    data.update(
        {
            "subtitle": activity.subtitle,
            "images": activity.image_urls or [],
            "categoryId": _sid(activity.category_id),
            "summary": activity.summary,
            "content": activity.content,
            "organizer": activity.organizer,
            "contactName": activity.contact_name,
            "contactPhone": activity.contact_phone,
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
            "waitlistEnabled": bool(activity.waitlist_enabled),
            "pendingOccupiesQuota": bool(activity.pending_occupies_quota),
            "requireMemberNo": False,
            "submitListVisibility": activity.submit_list_visibility or "hidden",
            "submitDisplayTiming": activity.submit_display_timing or "after_submit",
            "submitDisplayContent": activity.submit_display_content,
            "submitDisplayImages": activity.submit_display_images or [],
            "registrationNotice": activity.registration_notice
            or DEFAULT_REGISTRATION_NOTICE,
            "paymentTimeoutMinutes": activity.payment_timeout_minutes,
            "refundPolicy": activity.refund_policy,
            "checkin": {
                "enabled": bool(activity.checkin_enabled),
                "methods": activity.checkin_methods or [],
                "beforeMinutes": activity.checkin_before_minutes,
                "afterMinutes": activity.checkin_after_minutes,
                "radius": activity.checkin_radius,
            },
            "remindBeforeMinutes": activity.remind_before_minutes,
            "remindEnabled": bool(activity.remind_enabled),
            "share": {
                "title": activity.share_title,
                "imageUrl": activity.share_image_url,
            },
            "sort": activity.sort,
            "viewCount": activity.view_count,
            "form": form_summary,
            "sessions": [
                session_dict(
                    session,
                    session_counts.get(session.id),
                    bool(activity.waitlist_enabled),
                )
                for session in activity.sessions
            ],
            "stats": counts,
            "actions": {
                "canEdit": activity.status != "cancelled",
                "canPublish": activity.status in {"draft", "offline"},
                "canOffline": activity.status == "published",
                "canCancel": activity.status in {"published", "offline"},
                "canDelete": activity.status in {"draft", "cancelled"}
                and not has_registrations,
                "canCopy": True,
            },
            "version": activity.version,
        }
    )
    return data


def form_summary(form: Form | None) -> dict[str, Any] | None:
    if form is None:
        return None
    return {
        "id": _sid(form.id),
        "version": form.version,
        "status": form.status,
    }


def field_dict(field: FormField) -> dict[str, Any]:
    return {
        "id": _sid(field.id),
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
        "status": field.status,
    }


def form_dict(form: Form, include_fields: bool = True) -> dict[str, Any]:
    data = {
        "formId": _sid(form.id),
        "activityId": _sid(form.activity_id),
        "title": form.title,
        "description": form.description,
        "version": form.version,
        "status": form.status,
        "publishedAt": _dt(form.published_at),
        "updatedAt": _dt(form.updated_at),
    }
    if include_fields:
        data["fields"] = [field_dict(field) for field in form.fields]
    return data


def audit_dict(record: AuditRecord) -> dict[str, Any]:
    return {
        "id": _sid(record.id),
        "action": record.action,
        "operator": {
            "id": _sid(record.operator.id) if record.operator else None,
            "name": (
                record.operator.real_name or record.operator.username
                if record.operator
                else None
            ),
        },
        "remark": record.remark,
        "createdAt": _dt(record.created_at),
    }


def payment_dict(order) -> dict[str, Any] | None:
    if order is None:
        return None
    return {
        "orderNo": order.order_no,
        "amount": order.amount,
        "status": order.status,
        "expireAt": _dt(order.expire_at),
        "paidAt": _dt(order.paid_at),
    }


def registration_list_item(registration: Registration) -> dict[str, Any]:
    payment_status = registration.payment.status if registration.payment else "none"
    if registration.status == "pending_payment" and payment_status == "none":
        payment_status = "unpaid"
    return {
        "id": _sid(registration.id),
        "registrationNo": registration.registration_no,
        "displayName": registration.display_name,
        "displayPhone": registration.display_phone,
        "user": {
            "id": _sid(registration.user.id),
            "nickname": registration.user.nickname,
            "phoneMasked": mask_phone(registration.user.phone),
        },
        "activity": {
            "id": _sid(registration.activity.id),
            "title": registration.activity.title,
        },
        "session": (
            {
                "id": _sid(registration.session.id),
                "name": registration.session.name,
            }
            if registration.session
            else None
        ),
        "status": registration.status,
        "statusText": STATUS_TEXT.get(registration.status, registration.status),
        "paymentStatus": payment_status,
        "checkinStatus": (
            "checked_in"
            if registration.status == "checked_in" or registration.checkin
            else "unchecked"
        ),
        "waitlistNo": registration.waitlist_no,
        "lotteryResult": registration.lottery_result,
        "submittedAt": _dt(registration.submitted_at),
        "createdAt": _dt(registration.created_at),
    }


def registration_detail(registration: Registration) -> dict[str, Any]:
    data = registration_list_item(registration)
    data.update(
        {
            "user": {
                "id": _sid(registration.user.id),
                "nickname": registration.user.nickname,
                "avatarUrl": registration.user.avatar_url,
                "phone": registration.user.phone,
                "realName": registration.user.real_name,
                "memberNo": mask_member_no(registration.user.member_no),
                "status": "normal" if registration.user.status == 1 else "disabled",
            },
            "activity": {
                "id": _sid(registration.activity.id),
                "title": registration.activity.title,
                "coverUrl": registration.activity.cover_url,
                "startAt": _dt(registration.activity.start_at),
                "endAt": _dt(registration.activity.end_at),
                "signupEndAt": _dt(registration.activity.signup_end_at),
                "locationName": registration.activity.location_name,
            },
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
            "formSnapshot": registration.form_snapshot,
            "formData": mask_form_data(
                registration.form_data, mask_phone_fields=False
            ),
            "memberNoSnapshot": mask_member_no(registration.member_no_snapshot),
            "auditRemark": registration.audit_remark,
            "auditRecords": [audit_dict(record) for record in registration.audits],
            "payment": payment_dict(registration.payment),
            "checkin": (
                {
                    "checkInId": _sid(registration.checkin.id),
                    "method": registration.checkin.method,
                    "checkedInAt": _dt(registration.checkin.checked_in_at),
                    "operator": (
                        {
                            "id": _sid(registration.checkin.operator.id),
                            "name": registration.checkin.operator.real_name
                            or registration.checkin.operator.username,
                        }
                        if registration.checkin.operator
                        else None
                    ),
                    "distanceM": registration.checkin.distance_m,
                }
                if registration.checkin
                else None
            ),
            "actions": {
                "canAudit": registration.status == "pending",
                "canCancel": registration.status
                in {"pending", "waitlisted", "pending_payment", "approved"},
                "canPromote": registration.status == "waitlisted",
                "canRefund": bool(
                    registration.payment and registration.payment.status == "paid"
                ),
            },
            "source": registration.source,
            "submittedAt": _dt(registration.submitted_at),
            "createdAt": _dt(registration.created_at),
            "updatedAt": _dt(registration.updated_at),
        }
    )
    return data


def checkin_dict(checkin: CheckIn) -> dict[str, Any]:
    registration = checkin.registration
    user = registration.user if registration else checkin.user
    return {
        "id": _sid(checkin.id),
        "registrationId": _sid(checkin.registration_id),
        "user": {
            "id": _sid(user.id) if user else None,
            "nickname": user.nickname if user else None,
            "phoneMasked": mask_phone(user.phone) if user else None,
        },
        "activity": {
            "id": _sid(checkin.activity.id),
            "title": checkin.activity.title,
        },
        "session": (
            {
                "id": _sid(checkin.session.id),
                "name": checkin.session.name,
            }
            if checkin.session
            else None
        ),
        "method": checkin.method,
        "checkedInAt": _dt(checkin.checked_in_at),
        "operator": (
            {
                "id": _sid(checkin.operator.id),
                "name": checkin.operator.real_name or checkin.operator.username,
            }
            if checkin.operator
            else None
        ),
        "distanceM": checkin.distance_m,
    }
