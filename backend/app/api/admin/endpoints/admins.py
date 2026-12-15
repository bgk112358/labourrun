from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.admin.deps import require_super_admin
from app.api.deps import DbSession
from app.core.exceptions import AppError
from app.models import AdminUser
from app.schemas.admin import (
    AdminCreateRequest,
    AdminPasswordResetRequest,
    AdminRolesUpdateRequest,
    AdminStatusRequest,
)
from app.services.admin_users import (
    create_admin,
    list_admins,
    reset_admin_password,
    set_admin_status,
    update_admin_roles,
)
from app.utils.response import ok

router = APIRouter(prefix="/admins", tags=["admin-admins"])

SuperAdmin = Annotated[AdminUser, Depends(require_super_admin)]


@router.get("")
async def admins(db: DbSession, admin: SuperAdmin) -> dict:
    return ok(await list_admins(db))


@router.post("")
async def create(
    payload: AdminCreateRequest,
    db: DbSession,
    admin: SuperAdmin,
) -> dict:
    return ok(
        await create_admin(
            db,
            payload.username,
            payload.realName,
            payload.phone,
            payload.password,
            payload.roleCodes,
        )
    )


@router.put("/{admin_id}/roles")
async def set_admin_roles(
    admin_id: str,
    payload: AdminRolesUpdateRequest,
    db: DbSession,
    admin: SuperAdmin,
) -> dict:
    try:
        parsed = int(admin_id)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, "管理员不存在") from exc
    return ok(await update_admin_roles(db, parsed, payload.roleCodes))


def _parse_admin_id(admin_id: str) -> int:
    try:
        return int(admin_id)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, "管理员不存在") from exc


@router.put("/{admin_id}/status")
async def change_admin_status(
    admin_id: str,
    payload: AdminStatusRequest,
    db: DbSession,
    admin: SuperAdmin,
) -> dict:
    return ok(
        await set_admin_status(
            db, _parse_admin_id(admin_id), payload.status, admin
        )
    )


@router.post("/{admin_id}/reset-password")
async def reset_password(
    admin_id: str,
    payload: AdminPasswordResetRequest,
    db: DbSession,
    admin: SuperAdmin,
) -> dict:
    return ok(
        await reset_admin_password(
            db, _parse_admin_id(admin_id), payload.password, admin
        )
    )
