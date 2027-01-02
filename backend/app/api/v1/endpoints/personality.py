from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbSession
from app.schemas.personality import PersonalitySubmitRequest
from app.services import personality as personality_service
from app.services.personality import parse_result_id
from app.utils.response import ok

router = APIRouter(prefix="/personality", tags=["personality"])


@router.get("/questions")
async def questions(db: DbSession) -> dict:
    return ok(await personality_service.get_questions(db))


@router.post("/submit")
async def submit(
    payload: PersonalitySubmitRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(await personality_service.submit_test(db, user, payload))


@router.get("/mine")
async def my_results(
    db: DbSession,
    user: CurrentUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50, alias="pageSize"),
) -> dict:
    return ok(
        await personality_service.list_my_results(
            db, user, page=page, page_size=page_size
        )
    )


@router.get("/results/{result_id}")
async def result_detail(
    result_id: str,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(
        await personality_service.get_my_result(
            db, user, parse_result_id(result_id)
        )
    )
