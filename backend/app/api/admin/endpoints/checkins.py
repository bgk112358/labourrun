from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.admin.deps import require_permission
from app.api.deps import DbSession
from app.models import AdminUser
from app.schemas.checkin import ManualCheckinRequest
from app.services import checkins as checkin_service
from app.utils.response import ok

router = APIRouter(tags=["admin-checkins"])


@router.get("/check-ins")
async def list_checkins(
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("checkin:manage"))],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    activity_id: str | None = Query(default=None, alias="activityId"),
    session_id: str | None = Query(default=None, alias="sessionId"),
    method: str | None = None,
    keyword: str | None = None,
) -> dict:
    return ok(
        await checkin_service.list_checkins(
            db,
            admin,
            page=page,
            page_size=page_size,
            activity_id=activity_id,
            session_id=session_id,
            method=method,
            keyword=keyword,
        )
    )


@router.post("/check-ins/manual")
async def manual_checkin(
    payload: ManualCheckinRequest,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("checkin:manage"))],
) -> dict:
    return ok(await checkin_service.manual_checkin(db, admin, payload))


@router.get("/activities/{activity_id}/checkin-stats")
async def checkin_stats(
    activity_id: int,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("checkin:manage"))],
    session_id: int | None = Query(default=None, alias="sessionId"),
) -> dict:
    return ok(
        await checkin_service.checkin_stats(
            db, admin, activity_id, session_id=session_id
        )
    )
