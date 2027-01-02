from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.admin.deps import require_permission
from app.api.deps import DbSession
from app.models import AdminUser
from app.schemas.personality import PersonalityTypeUpdateRequest
from app.services import personality as personality_service
from app.services.personality import parse_result_id
from app.utils.response import ok

router = APIRouter(prefix="/personality", tags=["admin-personality"])

PersonalityAdmin = Annotated[
    AdminUser, Depends(require_permission("personality:manage"))
]


@router.get("/records")
async def list_records(
    db: DbSession,
    admin: PersonalityAdmin,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    keyword: str | None = Query(default=None, max_length=100),
    type_code: str | None = Query(default=None, alias="typeCode", max_length=4),
) -> dict:
    del admin
    return ok(
        await personality_service.list_admin_records(
            db,
            page=page,
            page_size=page_size,
            keyword=keyword,
            type_code=type_code,
        )
    )


@router.get("/records/{result_id}")
async def record_detail(
    result_id: str,
    db: DbSession,
    admin: PersonalityAdmin,
) -> dict:
    del admin
    return ok(
        await personality_service.get_admin_record(
            db, parse_result_id(result_id)
        )
    )


@router.get("/types")
async def list_types(
    db: DbSession,
    admin: PersonalityAdmin,
) -> dict:
    del admin
    return ok(await personality_service.list_admin_types(db))


@router.put("/types/{code}")
async def update_type(
    code: str,
    payload: PersonalityTypeUpdateRequest,
    db: DbSession,
    admin: PersonalityAdmin,
) -> dict:
    del admin
    return ok(await personality_service.update_admin_type(db, code, payload))


@router.get("/questions")
async def list_questions(
    db: DbSession,
    admin: PersonalityAdmin,
) -> dict:
    del admin
    return ok(await personality_service.list_admin_questions(db))
