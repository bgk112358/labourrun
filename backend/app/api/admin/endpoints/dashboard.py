from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.admin.deps import require_permission
from app.api.deps import DbSession
from app.models import AdminUser
from app.services.dashboard import dashboard_stats
from app.utils.response import ok

router = APIRouter(tags=["admin-dashboard"])


@router.get("/dashboard")
async def dashboard(
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("dashboard:view"))],
) -> dict:
    return ok(await dashboard_stats(db, admin))
