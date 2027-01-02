from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.admin.deps import require_permission
from app.api.deps import DbSession
from app.models import AdminUser
from app.schemas.english import (
    EnglishPassageImportRequest,
    EnglishPassageSaveRequest,
    EnglishVocabCreateRequest,
    EnglishVocabUpdateRequest,
)
from app.services import english as english_service
from app.services.english import parse_passage_id
from app.utils.response import ok

router = APIRouter(prefix="/english", tags=["admin-english"])

EnglishAdmin = Annotated[AdminUser, Depends(require_permission("english:manage"))]


@router.get("/passages")
async def list_passages(
    db: DbSession,
    admin: EnglishAdmin,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    level: str | None = Query(default=None, max_length=2),
    question_type: str | None = Query(default=None, alias="type", max_length=20),
    keyword: str | None = Query(default=None, max_length=100),
    status: str | None = Query(default=None, max_length=5),
) -> dict:
    del admin
    return ok(
        await english_service.list_admin_passages(
            db,
            page=page,
            page_size=page_size,
            level=level,
            question_type=question_type,
            keyword=keyword,
            status=status,
        )
    )


@router.post("/passages")
async def create_passage(
    payload: EnglishPassageSaveRequest,
    db: DbSession,
    admin: EnglishAdmin,
) -> dict:
    return ok(await english_service.create_admin_passage(db, admin, payload))


@router.post("/passages/import")
async def import_passages(
    payload: EnglishPassageImportRequest,
    db: DbSession,
    admin: EnglishAdmin,
) -> dict:
    return ok(await english_service.import_admin_passages(db, admin, payload))


@router.get("/passages/{passage_id}")
async def passage_detail(
    passage_id: str,
    db: DbSession,
    admin: EnglishAdmin,
) -> dict:
    del admin
    return ok(
        await english_service.get_admin_passage_detail(
            db, parse_passage_id(passage_id)
        )
    )


@router.put("/passages/{passage_id}")
async def update_passage(
    passage_id: str,
    payload: EnglishPassageSaveRequest,
    db: DbSession,
    admin: EnglishAdmin,
) -> dict:
    return ok(
        await english_service.update_admin_passage(
            db, admin, parse_passage_id(passage_id), payload
        )
    )


@router.delete("/passages/{passage_id}")
async def delete_passage(
    passage_id: str,
    db: DbSession,
    admin: EnglishAdmin,
) -> dict:
    del admin
    await english_service.delete_admin_passage(db, parse_passage_id(passage_id))
    return ok(None)


@router.get("/vocab")
async def list_vocab(
    db: DbSession,
    admin: EnglishAdmin,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    level: str | None = Query(default=None, max_length=2),
    keyword: str | None = Query(default=None, max_length=64),
) -> dict:
    del admin
    return ok(
        await english_service.list_admin_vocab(
            db, page=page, page_size=page_size, level=level, keyword=keyword
        )
    )


@router.post("/vocab")
async def create_vocab(
    payload: EnglishVocabCreateRequest,
    db: DbSession,
    admin: EnglishAdmin,
) -> dict:
    del admin
    return ok(await english_service.create_admin_vocab(db, payload))


@router.put("/vocab/{word}")
async def update_vocab(
    word: str,
    payload: EnglishVocabUpdateRequest,
    db: DbSession,
    admin: EnglishAdmin,
) -> dict:
    del admin
    return ok(await english_service.update_admin_vocab(db, word, payload))
