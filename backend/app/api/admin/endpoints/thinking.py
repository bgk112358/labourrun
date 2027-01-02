from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.admin.deps import require_permission
from app.api.deps import DbSession
from app.models import AdminUser
from app.services import thinking as thinking_service
from app.utils.response import ok

router = APIRouter(prefix="/thinking", tags=["admin-thinking"])

ThinkingAdmin = Annotated[
    AdminUser, Depends(require_permission("thinking:manage"))
]


@router.get("/records")
async def list_records(
    db: DbSession,
    admin: ThinkingAdmin,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    keyword: str | None = Query(default=None, max_length=100),
    level: str | None = Query(default=None, max_length=20),
) -> dict:
    del admin
    return ok(
        await thinking_service.list_admin_records(
            db,
            page=page,
            page_size=page_size,
            keyword=keyword,
            level=level,
        )
    )
