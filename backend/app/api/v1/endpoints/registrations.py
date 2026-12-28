from fastapi import APIRouter, Header, Query

from app.api.deps import CurrentUser, DbSession
from app.core.exceptions import AppError
from app.schemas.c_end import RegistrationBatchUpdateRequest, RegistrationCancelRequest
from app.services.c_end_registrations import (
    cancel_registration,
    get_registration,
    list_registrations,
    update_registrations_batch,
)
from app.utils.response import ok

router = APIRouter(prefix="/registrations", tags=["registrations"])


def _registration_id(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, "报名不存在") from exc


@router.get("")
async def registrations(
    db: DbSession,
    user: CurrentUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, alias="pageSize", ge=1, le=50),
    status: str | None = Query(None),
    activity_id: str | None = Query(None, alias="activityId"),
) -> dict:
    return ok(
        await list_registrations(
            db,
            user,
            page,
            page_size,
            status=status,
            activity_id=activity_id,
        )
    )


@router.put("/batch")
async def batch_update_registrations(
    payload: RegistrationBatchUpdateRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(await update_registrations_batch(db, user, payload))


@router.get("/{registration_id}")
async def registration_detail(
    registration_id: str,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(await get_registration(db, _registration_id(registration_id), user))


@router.post("/{registration_id}/cancel")
async def cancel(
    registration_id: str,
    payload: RegistrationCancelRequest,
    db: DbSession,
    user: CurrentUser,
    x_request_id: str | None = Header(None, alias="X-Request-Id"),
) -> dict:
    if x_request_id is not None and not (8 <= len(x_request_id) <= 64):
        raise AppError(40003, "X-Request-Id 格式不正确")
    return ok(
        await cancel_registration(
            db,
            _registration_id(registration_id),
            user,
            payload,
        )
    )
