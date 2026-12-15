import logging
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.security import create_access_token, hash_password, verify_password
from app.models import AdminUser, Role
from app.utils.snowflake import next_id

logger = logging.getLogger(__name__)


def admin_permission_codes(admin: AdminUser) -> set[str]:
    codes: set[str] = set()
    for role in admin.roles:
        if role.code == "super_admin":
            codes.add("*")
        for permission in role.permissions:
            codes.add(permission.code)
    return codes


def admin_role_codes(admin: AdminUser) -> set[str]:
    return {role.code for role in admin.roles}


def admin_sees_frozen(admin: AdminUser) -> bool:
    """项目管理员和超级管理员可以看到冻结活动。"""
    return bool(admin_role_codes(admin) & {"super_admin", "project_admin"})


def admin_data_scope(admin: AdminUser) -> str:
    if any(role.code == "super_admin" or role.data_scope == "all" for role in admin.roles):
        return "all"
    return "assigned"


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def admin_profile(admin: AdminUser) -> dict[str, Any]:
    permissions = sorted(admin_permission_codes(admin))
    if "*" in permissions:
        permissions = ["*"]
    return {
        "id": str(admin.id),
        "username": admin.username,
        "realName": admin.real_name,
        "phone": admin.phone,
        "status": "normal" if admin.status == 1 else "disabled",
        "mustChangePassword": bool(admin.must_change_password),
        "roles": [
            {"id": str(role.id), "name": role.name, "code": role.code}
            for role in admin.roles
        ],
        "permissions": permissions,
        "dataScope": admin_data_scope(admin),
        "lastLoginAt": _dt(admin.last_login_at),
        "createdAt": _dt(admin.created_at),
    }


def create_admin_token(admin: AdminUser) -> str:
    return create_access_token(
        str(admin.id),
        token_type="admin",
        expires_minutes=settings.admin_token_expire_minutes,
        extra={"ver": admin.token_version},
    )


async def authenticate_admin(
    session: AsyncSession, username: str, password: str
) -> AdminUser:
    result = await session.execute(
        select(AdminUser)
        .options(selectinload(AdminUser.roles).selectinload(Role.permissions))
        .where(AdminUser.username == username)
    )
    admin = result.scalar_one_or_none()
    if admin is None:
        raise AppError(40101, "用户名或密码错误")

    if admin.status != 1:
        raise AppError(40006, "账号已被禁用", http_status=403)

    now = datetime.now()
    if admin.locked_until and admin.locked_until > now:
        raise AppError(40102, "登录失败次数过多，账号已锁定")

    if not verify_password(password, admin.password_hash):
        admin.failed_login_count += 1
        if admin.failed_login_count >= 5:
            admin.locked_until = now + timedelta(minutes=15)
            admin.failed_login_count = 0
        await session.commit()
        raise AppError(40101, "用户名或密码错误")

    admin.failed_login_count = 0
    admin.locked_until = None
    admin.last_login_at = now
    await session.commit()
    return admin


async def bootstrap_admin(session: AsyncSession) -> None:
    """首次启动时按环境变量创建超级管理员，避免默认密码。"""
    if not settings.admin_init_password:
        return

    result = await session.execute(
        select(AdminUser).where(AdminUser.username == settings.admin_init_username)
    )
    if result.scalar_one_or_none() is not None:
        return

    result = await session.execute(select(Role).where(Role.code == "super_admin"))
    role = result.scalar_one_or_none()
    if role is None:
        logger.warning("super_admin role not found; skip admin bootstrap")
        return

    admin = AdminUser(
        id=next_id(),
        username=settings.admin_init_username,
        password_hash=hash_password(settings.admin_init_password),
        real_name=settings.admin_init_real_name,
        status=1,
        token_version=0,
        failed_login_count=0,
    )
    admin.roles.append(role)
    session.add(admin)
    try:
        await session.commit()
    except IntegrityError:
        # 多 worker 同时启动时，只有一个能创建成功
        await session.rollback()
        logger.info("initial admin already created by another worker")
        return
    logger.info("created initial admin: %s", settings.admin_init_username)
