from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.admin.deps import get_current_admin
from app.api.deps import DbSession
from app.core.config import settings
from app.core.exceptions import AppError
from app.core.security import hash_password, verify_password
from app.models import AdminUser
from app.schemas.admin import AdminLoginRequest, AdminPasswordChangeRequest
from app.services.admin_auth import (
    admin_profile,
    authenticate_admin,
    create_admin_token,
)
from app.utils.response import ok

router = APIRouter(prefix="/auth", tags=["admin-auth"])


@router.post("/login")
async def login(payload: AdminLoginRequest, db: DbSession) -> dict:
    admin = await authenticate_admin(db, payload.username, payload.password)
    token = create_admin_token(admin)
    return ok(
        {
            "token": token,
            "expiresIn": settings.admin_token_expire_minutes * 60,
            "admin": admin_profile(admin),
        }
    )


@router.get("/me")
async def me(
    admin: Annotated[AdminUser, Depends(get_current_admin)],
) -> dict:
    return ok(admin_profile(admin))


@router.put("/password")
async def change_password(
    payload: AdminPasswordChangeRequest,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(get_current_admin)],
) -> dict:
    if not verify_password(payload.oldPassword, admin.password_hash):
        raise AppError(40103, "原密码错误")
    admin.password_hash = hash_password(payload.newPassword)
    admin.must_change_password = 0
    admin.token_version += 1
    await db.commit()
    return ok(
        {
            "success": True,
            "token": create_admin_token(admin),
            "admin": admin_profile(admin),
        }
    )


@router.post("/logout")
async def logout(
    admin: Annotated[AdminUser, Depends(get_current_admin)],
) -> dict:
    # JWT 无状态；客户端丢弃 token 即可。如需服务端强制失效，可递增 token_version。
    return ok({"success": True})
