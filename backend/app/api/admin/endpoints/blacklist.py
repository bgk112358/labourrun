from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.admin.deps import require_permission
from app.api.deps import DbSession
from app.core.exceptions import AppError
from app.models import AdminUser
from app.schemas.admin import BlacklistCreateRequest
from app.services.admin_users import add_blacklist, list_blacklist, remove_blacklist
from app.utils.response import ok

router = APIRouter(prefix="/blacklist", tags=["admin-blacklist"])

BlacklistPermission = Annotated[AdminUser, Depends(require_permission("blacklist:manage"))]


@router.get("")
async def entries(
    db: DbSession,
    admin: BlacklistPermission,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, alias="pageSize", ge=1, le=100),
    entry_type: str | None = Query(None, alias="type"),
    keyword: str | None = Query(None, max_length=100),
) -> dict:
    return ok(
        await list_blacklist(
            db,
            page,
            page_size,
            entry_type=entry_type,
            keyword=keyword,
        )
    )


@router.post("")
async def create_entry(
    payload: BlacklistCreateRequest,
    db: DbSession,
    admin: BlacklistPermission,
) -> dict:
    return ok(
        await add_blacklist(
            db,
            admin,
            payload.type,
            payload.value,
            payload.reason,
        )
    )


@router.delete("/{entry_id}")
async def delete_entry(
    entry_id: str,
    db: DbSession,
    admin: BlacklistPermission,
) -> dict:
    try:
        parsed = int(entry_id)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, "黑名单记录不存在") from exc
    await remove_blacklist(db, parsed)
    return ok({"success": True})
