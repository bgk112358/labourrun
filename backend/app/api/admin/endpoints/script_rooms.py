from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.admin.deps import require_permission
from app.api.deps import DbSession
from app.core.exceptions import AppError
from app.models import AdminUser
from app.services import script_rooms as room_service
from app.utils.response import ok

router = APIRouter(prefix="/script-rooms", tags=["admin-script-rooms"])

RoomAdmin = Annotated[AdminUser, Depends(require_permission("script:room:list"))]


def _parse_id(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, "房间不存在") from exc


@router.get("")
async def list_script_rooms(
    db: DbSession,
    admin: RoomAdmin,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    keyword: str | None = Query(default=None, max_length=100),
    status: str | None = Query(default=None, max_length=20),
    script_id: str | None = Query(default=None, alias="scriptId"),
    date_from: str | None = Query(default=None, alias="dateFrom", max_length=40),
    date_to: str | None = Query(default=None, alias="dateTo", max_length=40),
) -> dict:
    return ok(
        await room_service.list_script_rooms(
            db,
            page=page,
            page_size=page_size,
            keyword=keyword,
            status=status,
            script_id=script_id,
            date_from=date_from,
            date_to=date_to,
        )
    )


@router.get("/{room_id}")
async def get_script_room(
    room_id: str,
    db: DbSession,
    admin: RoomAdmin,
) -> dict:
    return ok(await room_service.get_script_room_detail(db, _parse_id(room_id)))


@router.post("/{room_id}/players/{user_id}/remove")
async def remove_room_player(
    room_id: str,
    user_id: str,
    db: DbSession,
    admin: RoomAdmin,
) -> dict:
    return ok(
        await room_service.remove_room_player(
            db,
            _parse_id(room_id),
            _parse_id(user_id),
        )
    )
