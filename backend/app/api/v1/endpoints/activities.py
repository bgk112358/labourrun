from fastapi import APIRouter, Header, Query, Request, Response
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, OptionalUser
from app.core.exceptions import AppError
from app.models import Activity
from app.schemas.c_end import RegistrationCreateRequest
from app.services.c_end_activities import get_activity, get_form, list_activities
from app.services.c_end_registrations import submit_registration
from app.services.uploads import render_share_cover, resolve_upload_path
from app.utils.response import ok

router = APIRouter(prefix="/activities", tags=["activities"])


def _activity_id(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, "活动不存在") from exc


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",", 1)[0].strip()
    return request.client.host if request.client else None


@router.get("")
async def activities(
    db: DbSession,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, alias="pageSize", ge=1, le=50),
    category_id: str | None = Query(None, alias="categoryId"),
    keyword: str | None = Query(None, max_length=50),
    display_status: str | None = Query(None, alias="displayStatus"),
    sort: str = Query("latest"),
) -> dict:
    data = await list_activities(
        db,
        page,
        page_size,
        category_id=category_id,
        keyword=keyword,
        display_status_value=display_status,
        sort=sort,
    )
    return ok(data)


@router.get("/{activity_id}/share-cover")
async def activity_share_cover(
    activity_id: str,
    db: DbSession,
) -> Response:
    activity = await db.scalar(
        select(Activity).where(
            Activity.id == _activity_id(activity_id),
            Activity.deleted_at.is_(None),
        )
    )
    if not activity or not activity.cover_url:
        raise AppError(40401, "活动封面不存在", http_status=404)
    path = resolve_upload_path(activity.cover_url)
    if not path:
        raise AppError(40401, "活动封面不存在", http_status=404)
    content = render_share_cover(path)
    return Response(
        content=content,
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.get("/{activity_id}")
async def activity_detail(
    activity_id: str,
    db: DbSession,
    user: OptionalUser,
) -> dict:
    return ok(await get_activity(db, _activity_id(activity_id), user))


@router.get("/{activity_id}/form")
async def activity_form(
    activity_id: str,
    db: DbSession,
    user: OptionalUser,
    session_id: str | None = Query(None, alias="sessionId"),
) -> dict:
    return ok(
        await get_form(db, _activity_id(activity_id), user, session_id=session_id)
    )


@router.post("/{activity_id}/registrations")
async def create_registration(
    activity_id: str,
    payload: RegistrationCreateRequest,
    request: Request,
    db: DbSession,
    user: CurrentUser,
    x_request_id: str | None = Header(None, alias="X-Request-Id"),
) -> dict:
    if x_request_id is not None and not (8 <= len(x_request_id) <= 64):
        raise AppError(40003, "X-Request-Id 格式不正确")
    return ok(
        await submit_registration(
            db,
            _activity_id(activity_id),
            user,
            payload,
            submit_ip=_client_ip(request),
        )
    )
