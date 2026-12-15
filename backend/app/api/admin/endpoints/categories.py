from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.admin.deps import require_permission
from app.api.deps import DbSession
from app.models import AdminUser
from app.services.activities import list_categories
from app.utils.response import ok

router = APIRouter(tags=["admin-categories"])


@router.get("/categories")
async def categories(
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("activity:list"))],
) -> dict:
    return ok(await list_categories(db))
