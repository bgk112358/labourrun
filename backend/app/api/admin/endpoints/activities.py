from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.admin.deps import require_permission
from app.api.deps import DbSession
from app.models import AdminUser
from app.schemas.activity import (
    ActivityCreateRequest,
    ActivityStaffUpdateRequest,
    ActivityUpdateRequest,
    SessionIn,
    SessionUpdateRequest,
)
from app.schemas.form import FormSaveRequest
from app.services import activities as activity_service
from app.services import forms as form_service
from app.services.activity_staff import get_activity_staff, update_activity_staff
from app.utils.response import ok

router = APIRouter(prefix="/activities", tags=["admin-activities"])
sessions_router = APIRouter(prefix="/sessions", tags=["admin-sessions"])


@router.get("")
async def list_activities(
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("activity:list"))],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    keyword: str | None = None,
    status: str | None = None,
    category_id: str | None = Query(default=None, alias="categoryId"),
    sort: str = "createdAtDesc",
) -> dict:
    return ok(
        await activity_service.list_activities(
            db,
            admin,
            page=page,
            page_size=page_size,
            keyword=keyword,
            status=status,
            category_id=category_id,
            sort=sort,
        )
    )


@router.post("")
async def create_activity(
    payload: ActivityCreateRequest,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("activity:create"))],
) -> dict:
    return ok(await activity_service.create_activity(db, admin, payload))


@router.get("/{activity_id}")
async def get_activity(
    activity_id: int,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("activity:list"))],
) -> dict:
    return ok(await activity_service.get_activity(db, admin, activity_id))


@router.get("/{activity_id}/staff")
async def activity_staff(
    activity_id: int,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("activity:edit"))],
) -> dict:
    return ok(await get_activity_staff(db, admin, activity_id))


@router.put("/{activity_id}/staff")
async def save_activity_staff(
    activity_id: int,
    payload: ActivityStaffUpdateRequest,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("activity:edit"))],
) -> dict:
    return ok(
        await update_activity_staff(
            db,
            admin,
            activity_id,
            [item.model_dump() for item in payload.items],
        )
    )


@router.put("/{activity_id}")
async def update_activity(
    activity_id: int,
    payload: ActivityUpdateRequest,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("activity:edit"))],
) -> dict:
    return ok(
        await activity_service.update_activity(db, admin, activity_id, payload)
    )


@router.post("/{activity_id}/publish")
async def publish_activity(
    activity_id: int,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("activity:publish"))],
) -> dict:
    return ok(await activity_service.publish_activity(db, admin, activity_id))


@router.post("/{activity_id}/offline")
async def offline_activity(
    activity_id: int,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("activity:publish"))],
) -> dict:
    return ok(await activity_service.offline_activity(db, admin, activity_id))


@router.post("/{activity_id}/freeze")
async def freeze_activity(
    activity_id: int,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("activity:publish"))],
) -> dict:
    return ok(await activity_service.freeze_activity(db, admin, activity_id))


@router.post("/{activity_id}/unfreeze")
async def unfreeze_activity(
    activity_id: int,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("activity:publish"))],
) -> dict:
    return ok(await activity_service.unfreeze_activity(db, admin, activity_id))


@router.delete("/{activity_id}")
async def delete_activity(
    activity_id: int,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("activity:delete"))],
) -> dict:
    await activity_service.delete_activity(db, admin, activity_id)
    return ok({"success": True})


@router.get("/{activity_id}/sessions")
async def list_sessions(
    activity_id: int,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("session:manage"))],
) -> dict:
    return ok(await activity_service.list_sessions(db, admin, activity_id))


@router.post("/{activity_id}/sessions")
async def create_session(
    activity_id: int,
    payload: SessionIn,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("session:manage"))],
) -> dict:
    return ok(
        await activity_service.create_session(db, admin, activity_id, payload)
    )


@router.get("/{activity_id}/form")
async def get_form(
    activity_id: int,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("form:view"))],
) -> dict:
    return ok(await form_service.get_form(db, admin, activity_id))


@router.put("/{activity_id}/form")
async def save_form(
    activity_id: int,
    payload: FormSaveRequest,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("form:edit"))],
) -> dict:
    return ok(await form_service.save_form(db, admin, activity_id, payload))


@router.post("/{activity_id}/form/publish")
async def publish_form(
    activity_id: int,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("form:publish"))],
) -> dict:
    return ok(await form_service.publish_form(db, admin, activity_id))


@router.get("/{activity_id}/forms")
async def list_forms(
    activity_id: int,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("form:view"))],
) -> dict:
    return ok(await form_service.list_forms(db, admin))


@router.post("/{activity_id}/forms")
async def create_form(
    activity_id: int,
    payload: FormSaveRequest,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("form:edit"))],
) -> dict:
    return ok(await form_service.create_form(db, admin, payload))


@router.put("/{activity_id}/forms/{form_id}")
async def update_form(
    activity_id: int,
    form_id: int,
    payload: FormSaveRequest,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("form:edit"))],
) -> dict:
    return ok(await form_service.update_form(db, admin, form_id, payload))


@router.delete("/{activity_id}/forms/{form_id}")
async def delete_form(
    activity_id: int,
    form_id: int,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("form:edit"))],
) -> dict:
    await form_service.delete_form(db, admin, form_id)
    return ok({"deleted": True})


@sessions_router.put("/{session_id}")
async def update_session(
    session_id: int,
    payload: SessionUpdateRequest,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("session:manage"))],
) -> dict:
    return ok(
        await activity_service.update_session(db, admin, session_id, payload)
    )


@sessions_router.delete("/{session_id}")
async def delete_session(
    session_id: int,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("session:manage"))],
) -> dict:
    await activity_service.delete_session(db, admin, session_id)
    return ok({"success": True})
