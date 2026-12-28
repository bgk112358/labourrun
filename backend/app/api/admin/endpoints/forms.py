from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.admin.deps import require_permission
from app.api.deps import DbSession
from app.models import AdminUser
from app.schemas.form import FormSaveRequest
from app.services import forms as form_service
from app.utils.response import ok

router = APIRouter(prefix="/forms", tags=["admin-forms"])


@router.get("")
async def list_forms(
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("form:view"))],
) -> dict:
    return ok(await form_service.list_forms(db, admin))


@router.post("")
async def create_form(
    payload: FormSaveRequest,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("form:edit"))],
) -> dict:
    return ok(await form_service.create_form(db, admin, payload))


@router.put("/{form_id}")
async def update_form(
    form_id: int,
    payload: FormSaveRequest,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("form:edit"))],
) -> dict:
    return ok(await form_service.update_form(db, admin, form_id, payload))


@router.delete("/{form_id}")
async def delete_form(
    form_id: int,
    db: DbSession,
    admin: Annotated[AdminUser, Depends(require_permission("form:edit"))],
) -> dict:
    await form_service.delete_form(db, admin, form_id)
    return ok({"deleted": True})
