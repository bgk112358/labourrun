from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.api.admin.deps import require_permission
from app.api.deps import DbSession
from app.models import AdminUser
from app.schemas.registration import AuditRequest, RegistrationCancelRequest
from app.services import registrations as registration_service
from app.services.registration_reports import (
    build_registration_report,
    build_registration_report_export,
    content_disposition,
)
from app.utils.response import ok

router = APIRouter(prefix="/registrations", tags=["admin-registrations"])


@router.get("")
async def list_registrations(
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("registration:list"))],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    activity_id: str | None = Query(default=None, alias="activityId"),
    session_id: str | None = Query(default=None, alias="sessionId"),
    user_id: str | None = Query(default=None, alias="userId"),
    status: str | None = None,
    keyword: str | None = None,
) -> dict:
    return ok(
        await registration_service.list_registrations(
            db,
            admin,
            page=page,
            page_size=page_size,
            activity_id=activity_id,
            session_id=session_id,
            user_id=user_id,
            status=status,
            keyword=keyword,
        )
    )


@router.get("/report")
async def registration_report(
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("registration:list"))],
    activity_id: str = Query(alias="activityId"),
    session_id: str | None = Query(default=None, alias="sessionId"),
    status: str | None = None,
    submitted_from: str | None = Query(default=None, alias="submittedFrom"),
    submitted_to: str | None = Query(default=None, alias="submittedTo"),
    unmask: bool = False,
) -> dict:
    return ok(
        await build_registration_report(
            db,
            admin,
            activity_id=activity_id,
            session_id=session_id,
            status=status,
            submitted_from=submitted_from,
            submitted_to=submitted_to,
            unmask=unmask,
        )
    )


@router.get("/report/export")
async def export_registration_report(
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("registration:export"))],
    activity_id: str = Query(alias="activityId"),
    session_id: str | None = Query(default=None, alias="sessionId"),
    status: str | None = None,
    submitted_from: str | None = Query(default=None, alias="submittedFrom"),
    submitted_to: str | None = Query(default=None, alias="submittedTo"),
    unmask: bool = False,
    columns: str | None = None,
) -> Response:
    content, filename = await build_registration_report_export(
        db,
        admin,
        activity_id=activity_id,
        columns=columns,
        session_id=session_id,
        status=status,
        submitted_from=submitted_from,
        submitted_to=submitted_to,
        unmask=unmask,
    )
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": content_disposition(filename)},
    )


@router.get("/{registration_id}")
async def get_registration(
    registration_id: int,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("registration:view"))],
) -> dict:
    return ok(
        await registration_service.get_registration(db, admin, registration_id)
    )


@router.post("/{registration_id}/audit")
async def audit_registration(
    registration_id: int,
    payload: AuditRequest,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("registration:audit"))],
) -> dict:
    return ok(
        await registration_service.audit_registration(
            db, admin, registration_id, payload
        )
    )


@router.post("/{registration_id}/cancel")
async def cancel_registration(
    registration_id: int,
    payload: RegistrationCancelRequest,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("registration:cancel"))],
) -> dict:
    return ok(
        await registration_service.cancel_registration(
            db, admin, registration_id, payload
        )
    )
