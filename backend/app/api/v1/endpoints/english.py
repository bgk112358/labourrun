from fastapi import APIRouter, Query

from app.api.deps import DbSession
from app.services import english as english_service
from app.services.english import parse_passage_id
from app.utils.response import ok

router = APIRouter(prefix="/english", tags=["english"])


@router.get("/levels")
async def levels(db: DbSession) -> dict:
    return ok(await english_service.get_public_levels(db))


@router.get("/passages")
async def passages(
    db: DbSession,
    level: str = Query(..., min_length=2, max_length=2),
    type: str = Query(..., max_length=20),  # noqa: A002
) -> dict:
    return ok(await english_service.list_public_passages(db, level.upper(), type))


@router.get("/passages/{passage_id}")
async def passage_detail(passage_id: str, db: DbSession) -> dict:
    return ok(
        await english_service.get_public_passage(db, parse_passage_id(passage_id))
    )
