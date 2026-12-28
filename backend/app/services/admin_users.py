from collections import Counter, defaultdict
from datetime import datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import AppError
from app.core.security import hash_password
from app.models import (
    Activity,
    AdminUser,
    BlacklistEntry,
    Registration,
    Role,
    User,
)
from app.services.admin_auth import admin_sees_frozen
from app.services.blacklist import (
    active_entries,
    blacklist_dict,
    normalize_name,
    normalize_phone,
    normalize_value,
)
from app.services.serializers import STATUS_TEXT
from app.utils.snowflake import next_id

VALID_ENTRY_TYPES = {"phone", "name"}


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _mask_openid(openid: str | None) -> str:
    if not openid:
        return "-"
    return "***" + openid[-4:]


def _blacklist_sets(entries: list[BlacklistEntry]) -> tuple[set[str], set[str]]:
    phones = {entry.value for entry in entries if entry.type == "phone"}
    names = {entry.value for entry in entries if entry.type == "name"}
    return phones, names


async def _user_registrations(
    session: AsyncSession,
    user_ids: list[int],
    include_frozen: bool = True,
) -> dict[int, list[Registration]]:
    if not user_ids:
        return {}
    filters = [Registration.user_id.in_(user_ids)]
    if not include_frozen:
        filters.append(
            Registration.activity_id.in_(
                select(Activity.id).where(Activity.status != "frozen")
            )
        )
    result = await session.execute(
        select(Registration)
        .options(selectinload(Registration.activity))
        .where(*filters)
        .order_by(Registration.submitted_at.desc())
    )
    grouped: dict[int, list[Registration]] = defaultdict(list)
    for item in result.scalars().all():
        grouped[item.user_id].append(item)
    return grouped


def _registration_item(registration: Registration) -> dict[str, Any]:
    user = registration.user
    return {
        "id": str(registration.id),
        "registrationNo": registration.registration_no,
        "activityId": str(registration.activity_id),
        "activityTitle": registration.activity.title if registration.activity else None,
        "sessionId": (
            str(registration.session_id)
            if registration.session_id is not None
            else None
        ),
        "sessionName": registration.session.name if registration.session else None,
        "displayName": registration.display_name
        or (user.real_name if user else None)
        or (user.nickname if user else None),
        "displayPhone": registration.display_phone or (user.phone if user else None),
        "status": registration.status,
        "statusText": STATUS_TEXT.get(registration.status, registration.status),
        "submittedAt": _dt(registration.submitted_at),
    }


def _build_item(user: User, registrations: list[Registration], entries) -> dict[str, Any]:
    phones: list[str] = []
    names: list[str] = []
    if user.phone:
        phones.append(normalize_phone(user.phone) or user.phone)
    if user.real_name:
        names.append(normalize_name(user.real_name) or user.real_name)
    for registration in registrations:
        if registration.display_phone:
            value = normalize_phone(registration.display_phone)
            if value and value not in phones:
                phones.append(value)
        if registration.display_name:
            value = normalize_name(registration.display_name)
            if value and value not in names:
                names.append(value)

    blacklist_phones, blacklist_names = _blacklist_sets(entries)
    matches = [
        {"id": str(entry.id), "type": entry.type, "value": entry.value, "reason": entry.reason}
        for entry in entries
        if (entry.type == "phone" and entry.value in phones)
        or (entry.type == "name" and entry.value in names)
    ]
    latest = registrations[0] if registrations else None
    return {
        "id": str(user.id),
        "openidMask": _mask_openid(user.openid),
        "nickname": user.nickname,
        "realName": user.real_name or (latest.display_name if latest else None),
        "phone": user.phone or (latest.display_phone if latest else None),
        "memberNo": user.member_no,
        "status": "normal" if user.status == 1 else "disabled",
        "phones": phones,
        "names": names,
        "registrationCount": len(registrations),
        "latestRegistrationAt": _dt(
            max((item.submitted_at for item in registrations), default=None)
        ),
        "blacklisted": bool(matches),
        "blacklistMatches": matches,
        "createdAt": _dt(user.created_at),
    }


async def list_users(
    session: AsyncSession,
    admin: AdminUser,
    page: int,
    page_size: int,
    keyword: str | None = None,
    phone: str | None = None,
    real_name: str | None = None,
    duplicate_phone: bool = False,
    duplicate_name: bool = False,
    blacklisted_only: bool = False,
) -> dict[str, Any]:
    if page < 1 or page_size < 1 or page_size > 100:
        raise AppError(40003, "分页参数不合法")

    include_frozen = admin_sees_frozen(admin)
    # 左连接报名记录：没有报名记录的用户也必须出现在用户列表中
    base_query = select(User).outerjoin(Registration, Registration.user_id == User.id)
    if not include_frozen:
        base_query = base_query.outerjoin(
            Activity, Activity.id == Registration.activity_id
        ).where(
            or_(Registration.id.is_(None), Activity.status != "frozen")
        )
    rows = await session.execute(
        base_query.group_by(User.id).order_by(
            func.max(Registration.submitted_at).desc(), User.created_at.desc()
        )
    )
    users = list(rows.scalars().all())
    registrations = await _user_registrations(
        session, [user.id for user in users], include_frozen=include_frozen
    )
    entries = await active_entries(session)
    items = [
        _build_item(user, registrations.get(user.id, []), entries) for user in users
    ]

    openid_by_id = {str(user.id): (user.openid or "").lower() for user in users}
    phone_counts = Counter(
        value for item in items for value in item["phones"] if value
    )
    name_counts = Counter(value for item in items for value in item["names"] if value)

    if keyword:
        token = keyword.strip().lower()
        token_core = token.replace("*", "").strip()
        items = [
            item
            for item in items
            if token in (item["realName"] or "").lower()
            or token in (item["phone"] or "").lower()
            or token in (item["nickname"] or "").lower()
            or token in (item["memberNo"] or "").lower()
            or any(token in value.lower() for value in item["phones"] + item["names"])
            or (
                bool(token_core)
                and token_core in openid_by_id.get(item["id"], "")
            )
        ]
    if phone:
        token = normalize_phone(phone) or phone.strip()
        items = [item for item in items if any(token in value for value in item["phones"])]
    if real_name:
        token = normalize_name(real_name) or real_name.strip()
        items = [item for item in items if any(token in value for value in item["names"])]
    if duplicate_phone:
        items = [
            item for item in items if any(phone_counts[value] > 1 for value in item["phones"])
        ]
    if duplicate_name:
        items = [
            item for item in items if any(name_counts[value] > 1 for value in item["names"])
        ]
    if blacklisted_only:
        items = [item for item in items if item["blacklisted"]]

    total = len(items)
    start = (page - 1) * page_size
    return {
        "list": items[start : start + page_size],
        "page": page,
        "pageSize": page_size,
        "total": total,
    }


async def get_user_detail(
    session: AsyncSession, admin: AdminUser, user_id: int
) -> dict[str, Any]:
    user = await session.get(User, user_id)
    if user is None:
        raise AppError(40401, "用户不存在")
    registrations = (
        await _user_registrations(
            session, [user.id], include_frozen=admin_sees_frozen(admin)
        )
    ).get(user.id, [])
    entries = await active_entries(session)
    data = _build_item(user, registrations, entries)
    data["registrations"] = [_registration_item(item) for item in registrations]
    return data


async def list_blacklist(
    session: AsyncSession,
    page: int,
    page_size: int,
    entry_type: str | None = None,
    keyword: str | None = None,
) -> dict[str, Any]:
    if page < 1 or page_size < 1 or page_size > 100:
        raise AppError(40003, "分页参数不合法")
    filters = []
    if entry_type:
        if entry_type not in VALID_ENTRY_TYPES:
            raise AppError(40003, "黑名单类型不合法")
        filters.append(BlacklistEntry.type == entry_type)
    if keyword:
        filters.append(BlacklistEntry.value.like(f"%{keyword.strip()}%"))

    total = int(
        await session.scalar(
            select(func.count()).select_from(BlacklistEntry).where(*filters)
        )
        or 0
    )
    result = await session.execute(
        select(BlacklistEntry)
        .where(*filters)
        .order_by(BlacklistEntry.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return {
        "list": [blacklist_dict(item) for item in result.scalars().all()],
        "page": page,
        "pageSize": page_size,
        "total": total,
    }


async def add_blacklist(
    session: AsyncSession,
    admin: AdminUser,
    entry_type: str,
    value: str,
    reason: str | None = None,
) -> dict[str, Any]:
    if entry_type not in VALID_ENTRY_TYPES:
        raise AppError(40003, "黑名单类型不合法")
    try:
        normalized = normalize_value(entry_type, value)
    except ValueError as exc:
        raise AppError(40003, str(exc)) from exc

    existing = await session.scalar(
        select(BlacklistEntry).where(
            BlacklistEntry.type == entry_type,
            BlacklistEntry.value == normalized,
        )
    )
    if existing:
        if existing.status == 1:
            raise AppError(40901, "该手机号/姓名已在黑名单中")
        existing.status = 1
        existing.reason = reason
        existing.created_by = admin.id
        await session.commit()
        await session.refresh(existing)
        return blacklist_dict(existing)

    entry = BlacklistEntry(
        id=next_id(),
        type=entry_type,
        value=normalized,
        reason=reason,
        status=1,
        created_by=admin.id,
    )
    session.add(entry)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise AppError(40901, "该手机号/姓名已在黑名单中") from exc
    await session.refresh(entry)
    return blacklist_dict(entry)


async def remove_blacklist(session: AsyncSession, entry_id: int) -> None:
    entry = await session.get(BlacklistEntry, entry_id)
    if entry is None:
        raise AppError(40401, "黑名单记录不存在")
    await session.delete(entry)
    await session.commit()


ASSIGNABLE_ADMIN_ROLES = {"activity_admin", "project_admin"}


def _admin_dict(admin: AdminUser) -> dict[str, Any]:
    return {
        "id": str(admin.id),
        "username": admin.username,
        "realName": admin.real_name,
        "phone": admin.phone,
        "status": "normal" if admin.status == 1 else "disabled",
        "roles": [
            {"id": str(role.id), "name": role.name, "code": role.code}
            for role in admin.roles
        ],
        "roleCodes": [role.code for role in admin.roles],
        "lastLoginAt": _dt(admin.last_login_at),
        "createdAt": _dt(admin.created_at),
    }


async def create_admin(
    session: AsyncSession,
    username: str,
    real_name: str | None,
    phone: str | None,
    password: str,
    role_codes: list[str],
) -> dict[str, Any]:
    username = username.strip()
    if not username:
        raise AppError(40003, "账号不能为空")
    if any(code not in ASSIGNABLE_ADMIN_ROLES for code in role_codes):
        raise AppError(40003, "只能分配活动管理员或项目管理员")
    if not role_codes:
        raise AppError(40003, "至少选择一个管理员角色")

    exists = await session.scalar(
        select(AdminUser.id).where(AdminUser.username == username)
    )
    if exists is not None:
        raise AppError(40003, "管理员账号已存在")

    roles_result = await session.execute(
        select(Role).where(Role.code.in_(set(role_codes)))
    )
    roles = list(roles_result.scalars().all())
    if len(roles) != len(set(role_codes)):
        raise AppError(40401, "角色不存在")

    admin = AdminUser(
        id=next_id(),
        username=username,
        password_hash=hash_password(password),
        real_name=real_name or None,
        phone=phone or None,
        status=1,
        must_change_password=1,
        token_version=0,
        failed_login_count=0,
    )
    admin.roles = roles
    session.add(admin)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise AppError(40003, "管理员账号已存在") from exc
    return _admin_dict(admin)


async def list_admins(session: AsyncSession) -> list[dict[str, Any]]:
    result = await session.execute(
        select(AdminUser)
        .options(selectinload(AdminUser.roles))
        .order_by(AdminUser.id)
    )
    return [_admin_dict(admin) for admin in result.scalars().all()]


async def update_admin_roles(
    session: AsyncSession,
    admin_id: int,
    role_codes: list[str],
) -> dict[str, Any]:
    result = await session.execute(
        select(AdminUser)
        .options(selectinload(AdminUser.roles))
        .where(AdminUser.id == admin_id)
    )
    admin = result.scalar_one_or_none()
    if admin is None:
        raise AppError(40401, "管理员不存在")

    if any(code not in ASSIGNABLE_ADMIN_ROLES for code in role_codes):
        raise AppError(40003, "只能分配活动管理员或项目管理员")

    roles_result = await session.execute(select(Role).where(Role.code.in_(role_codes)))
    roles = list(roles_result.scalars().all())
    if len(roles) != len(set(role_codes)):
        raise AppError(40401, "角色不存在")

    admin.roles = [
        role for role in admin.roles if role.code not in ASSIGNABLE_ADMIN_ROLES
    ] + roles
    await session.commit()
    result = await session.execute(
        select(AdminUser)
        .options(selectinload(AdminUser.roles))
        .where(AdminUser.id == admin_id)
    )
    return _admin_dict(result.scalar_one())


async def set_admin_status(
    session: AsyncSession,
    admin_id: int,
    status: str,
    actor: AdminUser,
) -> dict[str, Any]:
    if status not in {"normal", "disabled"}:
        raise AppError(40003, "管理员状态不合法")
    result = await session.execute(
        select(AdminUser)
        .options(selectinload(AdminUser.roles))
        .where(AdminUser.id == admin_id)
    )
    target = result.scalar_one_or_none()
    if target is None:
        raise AppError(40401, "管理员不存在")
    if target.id == actor.id:
        raise AppError(40003, "不能禁用当前登录账号")
    if any(role.code == "super_admin" for role in target.roles):
        raise AppError(40003, "不能禁用超级管理员")

    target.status = 1 if status == "normal" else 0
    if status == "disabled":
        target.token_version += 1
    await session.commit()
    result = await session.execute(
        select(AdminUser)
        .options(selectinload(AdminUser.roles))
        .where(AdminUser.id == admin_id)
    )
    return _admin_dict(result.scalar_one())


async def reset_admin_password(
    session: AsyncSession,
    admin_id: int,
    password: str,
    actor: AdminUser,
) -> dict[str, Any]:
    result = await session.execute(
        select(AdminUser)
        .options(selectinload(AdminUser.roles))
        .where(AdminUser.id == admin_id)
    )
    target = result.scalar_one_or_none()
    if target is None:
        raise AppError(40401, "管理员不存在")
    if target.id == actor.id:
        raise AppError(40003, "请使用修改密码功能修改当前账号密码")

    target.password_hash = hash_password(password)
    target.must_change_password = 1
    target.token_version += 1
    target.failed_login_count = 0
    target.locked_until = None
    await session.commit()
    result = await session.execute(
        select(AdminUser)
        .options(selectinload(AdminUser.roles))
        .where(AdminUser.id == admin_id)
    )
    return _admin_dict(result.scalar_one())
