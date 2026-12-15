from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import AppError
from app.models import (
    Activity,
    ActivityStaff,
    AdminUser,
    AuditRecord,
    CheckIn,
    PaymentOrder,
    Registration,
    User,
)
from app.schemas.registration import AuditRequest, RegistrationCancelRequest
from app.services.activities import ensure_activity_scope
from app.services.admin_auth import admin_data_scope, admin_sees_frozen
from app.services.serializers import activity_capacity, registration_detail, registration_list_item
from app.services.waitlist import promote_one
from app.utils.snowflake import next_id

VALID_STATUSES = {
    "pending",
    "entered",
    "waitlisted",
    "pending_payment",
    "approved",
    "rejected",
    "lost",
    "cancelled",
    "checked_in",
}
ACCEPTED_STATUSES = {"pending_payment", "approved", "checked_in"}


async def _load_registration(session: AsyncSession, registration_id: int) -> Registration:
    result = await session.execute(
        select(Registration)
        .options(
            selectinload(Registration.audits).selectinload(AuditRecord.operator),
            selectinload(Registration.checkin).selectinload(CheckIn.operator),
            selectinload(Registration.payment),
        )
        .where(Registration.id == registration_id)
    )
    registration = result.scalar_one_or_none()
    if registration is None:
        raise AppError(40401, "报名不存在")
    return registration


async def _ensure_scope(
    session: AsyncSession, admin: AdminUser, registration: Registration
) -> None:
    if registration.activity.status == "frozen" and not admin_sees_frozen(admin):
        raise AppError(40302, "无数据权限", http_status=403)
    if admin_data_scope(admin) == "all":
        return
    await ensure_activity_scope(session, admin, registration.activity)


async def _occupied_count(
    session: AsyncSession,
    activity: Activity,
    session_id: int | None,
    exclude_registration_id: int | None = None,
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
    if exclude_registration_id is not None:
        filters.append(Registration.id != exclude_registration_id)
    count = await session.scalar(
        select(func.count()).select_from(Registration).where(*filters)
    )
    return int(count or 0)


async def list_registrations(
    session: AsyncSession,
    admin: AdminUser,
    page: int,
    page_size: int,
    activity_id: str | int | None = None,
    session_id: str | int | None = None,
    user_id: str | int | None = None,
    status: str | None = None,
    keyword: str | None = None,
) -> dict[str, Any]:
    filters = []
    if activity_id is not None:
        filters.append(Registration.activity_id == int(activity_id))
    if session_id is not None:
        filters.append(Registration.session_id == int(session_id))
    if user_id is not None:
        try:
            parsed_user_id = int(user_id)
        except (TypeError, ValueError) as exc:
            raise AppError(40003, "用户ID不合法") from exc
        filters.append(Registration.user_id == parsed_user_id)
    if status:
        statuses = {item.strip() for item in status.split(",") if item.strip()}
        if not statuses or not statuses.issubset(VALID_STATUSES):
            raise AppError(40003, "报名状态参数不合法")
        filters.append(Registration.status.in_(statuses))
    if keyword:
        token = f"%{keyword}%"
        user_ids = select(User.id).where(
            or_(User.nickname.like(token), User.phone.like(token))
        )
        filters.append(
            or_(
                Registration.registration_no.like(token),
                Registration.display_name.like(token),
                Registration.display_phone.like(token),
                Registration.user_id.in_(user_ids),
            )
        )
    if not admin_sees_frozen(admin):
        filters.append(
            Registration.activity_id.in_(
                select(Activity.id).where(Activity.status != "frozen")
            )
        )
    if admin_data_scope(admin) != "all":
        filters.append(
            Registration.activity_id.in_(
                select(ActivityStaff.activity_id).where(
                    ActivityStaff.admin_id == admin.id
                )
            )
        )

    total = await session.scalar(
        select(func.count()).select_from(Registration).where(*filters)
    )
    result = await session.execute(
        select(Registration)
        .where(*filters)
        .order_by(Registration.submitted_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    registrations = list(result.scalars().all())
    return {
        "list": [registration_list_item(item) for item in registrations],
        "page": page,
        "pageSize": page_size,
        "total": int(total or 0),
    }


async def get_registration(
    session: AsyncSession, admin: AdminUser, registration_id: int
) -> dict[str, Any]:
    registration = await _load_registration(session, registration_id)
    await _ensure_scope(session, admin, registration)
    return registration_detail(registration)


async def audit_registration(
    session: AsyncSession,
    admin: AdminUser,
    registration_id: int,
    payload: AuditRequest,
) -> dict[str, Any]:
    registration = await _load_registration(session, registration_id)
    await _ensure_scope(session, admin, registration)
    if registration.status != "pending":
        raise AppError(42401, "报名状态不允许审核")

    activity = registration.activity
    if payload.action == "approve":
        capacity = (
            registration.session.quota
            if registration.session is not None
            else activity_capacity(activity)
        )
        occupied = await _occupied_count(
            session,
            activity,
            registration.session_id,
            exclude_registration_id=registration.id,
        )
        if capacity is not None and occupied >= capacity:
            raise AppError(42404, "名额已满，无法通过")

        registration.status = "approved"
        if activity.fee > 0:
            order = PaymentOrder(
                id=next_id(),
                order_no=f"P{datetime.now():%Y%m%d%H%M%S}{str(registration.id)[-6:]}",
                activity_id=activity.id,
                registration_id=registration.id,
                user_id=registration.user_id,
                amount=activity.fee,
                status="unpaid",
                description=f"{activity.title} 报名费",
                expire_at=datetime.now()
                + timedelta(minutes=activity.payment_timeout_minutes),
            )
            session.add(order)
            registration.status = "pending_payment"
    else:
        registration.status = "rejected"
        await session.flush()
        await promote_one(session, activity, registration.session_id)

    registration.audit_remark = payload.remark
    registration.audited_by = admin.id
    registration.audited_at = datetime.now()
    session.add(
        AuditRecord(
            id=next_id(),
            registration_id=registration.id,
            action=payload.action,
            operator_id=admin.id,
            remark=payload.remark,
        )
    )
    await session.commit()
    return await get_registration(session, admin, registration.id)


async def cancel_registration(
    session: AsyncSession,
    admin: AdminUser,
    registration_id: int,
    payload: RegistrationCancelRequest,
) -> dict[str, Any]:
    registration = await _load_registration(session, registration_id)
    await _ensure_scope(session, admin, registration)
    if registration.status not in {
        "pending",
        "waitlisted",
        "pending_payment",
        "approved",
    }:
        raise AppError(42402, "报名状态不允许取消")
    if registration.payment and registration.payment.status == "paid":
        raise AppError(43003, "退款功能待接入，暂不能取消已支付报名")

    if registration.payment and registration.payment.status == "unpaid":
        registration.payment.status = "closed"
    registration.status = "cancelled"
    registration.cancelled_at = datetime.now()
    registration.cancel_reason = payload.reason
    await session.flush()
    await promote_one(session, registration.activity, registration.session_id)
    await session.commit()
    return await get_registration(session, admin, registration.id)
