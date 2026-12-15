from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.admin.deps import require_permission
from app.api.deps import DbSession
from app.models import AdminUser
from app.services.operation_logs import list_operation_logs
from app.utils.response import ok

router = APIRouter(prefix="/logs", tags=["admin-logs"])


@router.get("")
async def logs(
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("system:log"))],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    keyword: str | None = Query(default=None, max_length=100),
    action: str | None = Query(default=None, max_length=100),
    operator_id: str | None = Query(default=None, alias="operatorId"),
) -> dict:
    return ok(
        await list_operation_logs(
            db,
            page,
            page_size,
            keyword=keyword,
            action=action,
            operator_id=operator_id,
        )
    )
