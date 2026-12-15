from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import AppError
from app.models import ActivityStaff, AdminUser
from app.services.activities import _load_activity, ensure_activity_scope
from app.services.admin_auth import admin_role_codes
from app.utils.snowflake import next_id

STAFF_ROLE_TEXT = {"manager": "活动管理", "checkin": "签到核销"}


def _admin_brief(admin: AdminUser) -> dict[str, Any]:
    return {
        "id": str(admin.id),
        "username": admin.username,
        "realName": admin.real_name,
        "phone": admin.phone,
        "status": "normal" if admin.status == 1 else "disabled",
        "roleCodes": sorted(admin_role_codes(admin)),
    }


async def get_activity_staff(
    session: AsyncSession, admin: AdminUser, activity_id: int
) -> dict[str, Any]:
    activity = await _load_activity(session, activity_id)
    await ensure_activity_scope(session, admin, activity)

    rows = await session.execute(
        select(ActivityStaff)
        .options(selectinload(ActivityStaff.admin).selectinload(AdminUser.roles))
        .where(ActivityStaff.activity_id == activity.id)
    )
    staff_rows = list(rows.scalars().all())

    admins_result = await session.execute(
        select(AdminUser)
        .options(selectinload(AdminUser.roles))
        .where(AdminUser.status == 1)
        .order_by(AdminUser.id)
    )
    admins = [_admin_brief(item) for item in admins_result.scalars().all()]
    return {
        "activityId": str(activity.id),
        "admins": admins,
        "staff": [
            {
                "adminId": str(item.admin_id),
                "staffRole": item.staff_role,
                "staffRoleText": STAFF_ROLE_TEXT.get(item.staff_role, item.staff_role),
                "admin": _admin_brief(item.admin) if item.admin else None,
            }
            for item in staff_rows
        ],
    }


async def update_activity_staff(
    session: AsyncSession,
    admin: AdminUser,
    activity_id: int,
    items: list[dict[str, Any]],
) -> dict[str, Any]:
    activity = await _load_activity(session, activity_id)
    await ensure_activity_scope(session, admin, activity)

    normalized: dict[int, str] = {}
    for item in items:
        try:
            admin_id = int(item["adminId"])
        except (TypeError, ValueError, KeyError) as exc:
            raise AppError(40003, "管理员ID不合法") from exc
        role = str(item.get("staffRole") or "")
        if role not in STAFF_ROLE_TEXT:
            raise AppError(40003, "工作人员角色不合法")
        if admin_id in normalized:
            raise AppError(40003, "同一管理员不能重复分配")
        normalized[admin_id] = role

    if normalized:
        exists = await session.scalars(
            select(AdminUser.id).where(
                AdminUser.id.in_(normalized), AdminUser.status == 1
            )
        )
        found = set(exists.all())
        missing = set(normalized) - found
        if missing:
            raise AppError(40003, "存在不可用的管理员")

    existing = await session.execute(
        select(ActivityStaff).where(ActivityStaff.activity_id == activity.id)
    )
    for row in existing.scalars().all():
        await session.delete(row)
    await session.flush()
    for admin_id, role in normalized.items():
        session.add(
            ActivityStaff(
                id=next_id(),
                activity_id=activity.id,
                admin_id=admin_id,
                staff_role=role,
            )
        )
    await session.commit()
    return await get_activity_staff(session, admin, activity_id)
