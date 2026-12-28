from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.api.admin.deps import require_any_permission, require_permission
from app.api.deps import DbSession
from app.models import AdminUser
from app.schemas.survey import SurveyCreateRequest, SurveySaveRequest
from app.services import surveys as survey_service
from app.services.surveys import content_disposition, parse_survey_id
from app.utils.response import ok

router = APIRouter(prefix="/surveys", tags=["admin-surveys"])

SurveyListAdmin = Annotated[
    AdminUser, Depends(require_any_permission("survey:list", "survey:manage"))
]
SurveyManageAdmin = Annotated[
    AdminUser, Depends(require_permission("survey:manage"))
]


@router.get("")
async def list_surveys(
    db: DbSession,
    admin: SurveyListAdmin,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    keyword: str | None = Query(default=None, max_length=100),
    status: str | None = Query(default=None, max_length=20),
) -> dict:
    return ok(
        await survey_service.list_surveys(
            db,
            admin,
            page=page,
            page_size=page_size,
            keyword=keyword,
            status=status,
        )
    )


@router.post("")
async def create_survey(
    payload: SurveyCreateRequest,
    db: DbSession,
    admin: SurveyManageAdmin,
) -> dict:
    return ok(await survey_service.create_survey(db, admin, payload))


@router.get("/{survey_id}")
async def get_survey(
    survey_id: str,
    db: DbSession,
    admin: SurveyListAdmin,
) -> dict:
    return ok(
        await survey_service.get_survey_detail(db, parse_survey_id(survey_id))
    )


@router.put("/{survey_id}")
async def save_survey(
    survey_id: str,
    payload: SurveySaveRequest,
    db: DbSession,
    admin: SurveyManageAdmin,
) -> dict:
    return ok(
        await survey_service.save_survey(
            db, admin, parse_survey_id(survey_id), payload
        )
    )


@router.post("/{survey_id}/publish")
async def publish_survey(
    survey_id: str,
    db: DbSession,
    admin: SurveyManageAdmin,
) -> dict:
    return ok(
        await survey_service.publish_survey(db, admin, parse_survey_id(survey_id))
    )


@router.post("/{survey_id}/close")
async def close_survey(
    survey_id: str,
    db: DbSession,
    admin: SurveyManageAdmin,
) -> dict:
    return ok(
        await survey_service.close_survey(db, admin, parse_survey_id(survey_id))
    )


@router.post("/{survey_id}/duplicate")
async def duplicate_survey(
    survey_id: str,
    db: DbSession,
    admin: SurveyManageAdmin,
) -> dict:
    return ok(
        await survey_service.duplicate_survey(db, admin, parse_survey_id(survey_id))
    )


@router.delete("/{survey_id}")
async def delete_survey(
    survey_id: str,
    db: DbSession,
    admin: SurveyManageAdmin,
) -> dict:
    await survey_service.delete_survey(db, parse_survey_id(survey_id))
    return ok({"success": True})


@router.get("/{survey_id}/stats")
async def survey_stats(
    survey_id: str,
    db: DbSession,
    admin: SurveyListAdmin,
) -> dict:
    return ok(await survey_service.get_survey_stats(db, parse_survey_id(survey_id)))


@router.get("/{survey_id}/responses")
async def survey_responses(
    survey_id: str,
    db: DbSession,
    admin: SurveyListAdmin,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
) -> dict:
    return ok(
        await survey_service.list_survey_responses(
            db,
            parse_survey_id(survey_id),
            page=page,
            page_size=page_size,
        )
    )


@router.get("/{survey_id}/export")
async def export_survey(
    survey_id: str,
    db: DbSession,
    admin: SurveyManageAdmin,
) -> Response:
    content, filename = await survey_service.export_survey_responses(
        db, parse_survey_id(survey_id)
    )
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": content_disposition(filename)},
    )
