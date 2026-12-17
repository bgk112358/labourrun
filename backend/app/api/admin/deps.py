from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.deps import DbSession, bearer_scheme
from app.core.exceptions import AppError
from app.core.security import decode_token
from app.models import AdminUser, Role
from app.services.admin_auth import admin_permission_codes


async def get_current_admin(
    db: DbSession,
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer_scheme)
    ],
) -> AdminUser:
    if credentials is None:
        raise AppError(40001, "未登录或登录已过期", http_status=401)

    payload = decode_token(credentials.credentials)
    if payload.get("type") != "admin":
        raise AppError(40001, "登录凭证无效", http_status=401)

    try:
        admin_id = int(payload.get("sub"))
    except (TypeError, ValueError) as exc:
        raise AppError(40001, "登录凭证无效", http_status=401) from exc

    result = await db.execute(
        select(AdminUser)
        .options(selectinload(AdminUser.roles).selectinload(Role.permissions))
        .where(AdminUser.id == admin_id)
    )
    admin = result.scalar_one_or_none()
    if admin is None or admin.status != 1:
        raise AppError(40006, "账号已被禁用", http_status=403)
    if payload.get("ver") != admin.token_version:
        raise AppError(40001, "登录凭证已失效", http_status=401)
    allowed_when_must_change = {
        "/admin/v1/auth/me",
        "/admin/v1/auth/password",
        "/admin/v1/auth/logout",
    }
    if admin.must_change_password and request.url.path not in allowed_when_must_change:
        raise AppError(40304, "请先修改初始密码", http_status=403)
    request.state.admin_id = admin.id
    return admin


def require_permission(code: str):
    async def checker(
        admin: Annotated[AdminUser, Depends(get_current_admin)],
    ) -> AdminUser:
        permissions = admin_permission_codes(admin)
        if "*" not in permissions and code not in permissions:
            raise AppError(40301, "无操作权限", http_status=403)
        return admin

    return checker


def require_any_permission(*codes: str):
    async def checker(
        admin: Annotated[AdminUser, Depends(get_current_admin)],
    ) -> AdminUser:
        permissions = admin_permission_codes(admin)
        if "*" not in permissions and not any(code in permissions for code in codes):
            raise AppError(40301, "无操作权限", http_status=403)
        return admin

    return checker


async def require_super_admin(
    admin: Annotated[AdminUser, Depends(get_current_admin)],
) -> AdminUser:
    permissions = admin_permission_codes(admin)
    if "*" not in permissions:
        raise AppError(40301, "仅超级管理员可操作", http_status=403)
    return admin
