from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.admin.deps import require_permission
from app.api.deps import DbSession
from app.core.exceptions import AppError
from app.models import AdminUser
from app.services.admin_users import get_user_detail, list_users
from app.utils.response import ok

router = APIRouter(prefix="/users", tags=["admin-users"])

UserListPermission = Annotated[AdminUser, Depends(require_permission("user:list"))]
UserViewPermission = Annotated[AdminUser, Depends(require_permission("user:view"))]


@router.get("")
async def users(
    db: DbSession,
    admin: UserListPermission,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, alias="pageSize", ge=1, le=100),
    keyword: str | None = Query(None, max_length=100),
    phone: str | None = Query(None, max_length=30),
    real_name: str | None = Query(None, alias="realName", max_length=50),
    duplicate_phone: bool = Query(False, alias="duplicatePhone"),
    duplicate_name: bool = Query(False, alias="duplicateName"),
    blacklisted: bool = Query(False),
) -> dict:
    return ok(
        await list_users(
            db,
            admin,
            page,
            page_size,
            keyword=keyword,
            phone=phone,
            real_name=real_name,
            duplicate_phone=duplicate_phone,
            duplicate_name=duplicate_name,
            blacklisted_only=blacklisted,
        )
    )


@router.get("/{user_id}")
async def user_detail(
    user_id: str,
    db: DbSession,
    admin: UserViewPermission,
) -> dict:
    try:
        parsed = int(user_id)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, "用户不存在") from exc
    return ok(await get_user_detail(db, admin, parsed))
