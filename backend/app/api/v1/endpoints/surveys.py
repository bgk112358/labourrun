from fastapi import APIRouter, Query, Request

from app.api.deps import CurrentUser, DbSession, OptionalUser
from app.core.exceptions import AppError
from app.schemas.c_end_survey import SurveySubmitRequest
from app.services import c_end_surveys as survey_service
from app.utils.response import ok

router = APIRouter(prefix="/surveys", tags=["surveys"])


def _survey_id(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, "问卷不存在或未发布") from exc


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",", 1)[0].strip()
    return request.client.host if request.client else None


@router.get("")
async def surveys(
    db: DbSession,
    user: OptionalUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50, alias="pageSize"),
) -> dict:
    return ok(
        await survey_service.list_published_surveys(
            db, user, page=page, page_size=page_size
        )
    )


@router.get("/mine")
async def my_surveys(
    db: DbSession,
    user: CurrentUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50, alias="pageSize"),
) -> dict:
    return ok(
        await survey_service.list_my_surveys(
            db, user, page=page, page_size=page_size
        )
    )


@router.delete("/mine/{survey_id}")
async def delete_my_survey(
    survey_id: str,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(
        await survey_service.delete_my_survey(db, _survey_id(survey_id), user)
    )


@router.get("/{survey_id}")
async def survey_detail(
    survey_id: str,
    db: DbSession,
    user: OptionalUser,
) -> dict:
    return ok(
        await survey_service.get_published_survey(db, _survey_id(survey_id), user)
    )


@router.post("/{survey_id}/submit")
async def submit_survey(
    survey_id: str,
    payload: SurveySubmitRequest,
    request: Request,
    db: DbSession,
    user: OptionalUser,
) -> dict:
    return ok(
        await survey_service.submit_survey_answer(
            db,
            _survey_id(survey_id),
            user,
            payload,
            submit_ip=_client_ip(request),
            user_agent=request.headers.get("user-agent"),
        )
    )
