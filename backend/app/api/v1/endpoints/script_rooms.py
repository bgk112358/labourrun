from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbSession, OptionalUser
from app.core.exceptions import AppError
from app.schemas.c_end_script import (
    RoleAssignRequest,
    RoleClaimRequest,
    RoomKickRequest,
    RoomSearchRequest,
    RoomTaskRequest,
    RoomVisibilityRequest,
    RoomVoteRequest,
    ScriptRoomCreateRequest,
    ScriptRoomJoinRequest,
)
from app.services import c_end_script_rooms as room_service
from app.utils.response import ok

router = APIRouter(prefix="/script-rooms", tags=["script-rooms"])


def _parse_id(value: str, message: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, message) from exc


@router.post("")
async def create_room(
    payload: ScriptRoomCreateRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(await room_service.create_room(db, user, payload.scriptId))


@router.get("/preview")
async def preview_room(
    db: DbSession,
    user: CurrentUser,
    code: str = Query(min_length=1, max_length=20),
) -> dict:
    return ok(await room_service.preview_room(db, user, code))


@router.post("/join")
async def join_room(
    payload: ScriptRoomJoinRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(await room_service.join_room(db, user, payload.roomCode))


@router.get("/mine")
async def my_rooms(
    db: DbSession,
    user: CurrentUser,
    status: str | None = Query(default=None, max_length=20),
) -> dict:
    return ok(await room_service.my_rooms(db, user, status))


@router.get("/public")
async def public_rooms(
    db: DbSession,
    user: OptionalUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=20, alias="pageSize"),
) -> dict:
    return ok(
        await room_service.list_public_rooms(
            db,
            user,
            page=page,
            page_size=page_size,
        )
    )


@router.get("/{room_id}/state")
async def room_state(
    room_id: str,
    db: DbSession,
    user: CurrentUser,
    version: int | None = Query(default=None, ge=0),
) -> dict:
    return ok(
        await room_service.get_room_state(
            db,
            _parse_id(room_id, "房间不存在"),
            user,
            version=version,
        )
    )


@router.post("/{room_id}/leave")
async def leave_room(
    room_id: str,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(
        await room_service.leave_room(db, _parse_id(room_id, "房间不存在"), user)
    )


@router.post("/{room_id}/dissolve")
async def dissolve_room(
    room_id: str,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(
        await room_service.dissolve_room(db, _parse_id(room_id, "房间不存在"), user)
    )


@router.post("/{room_id}/roles/claim")
async def claim_role(
    room_id: str,
    payload: RoleClaimRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(
        await room_service.claim_role(
            db,
            _parse_id(room_id, "房间不存在"),
            user,
            payload.characterId,
        )
    )


@router.post("/{room_id}/roles/assign")
async def assign_role(
    room_id: str,
    payload: RoleAssignRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(
        await room_service.assign_role(
            db,
            _parse_id(room_id, "房间不存在"),
            user,
            payload.userId,
            payload.characterId,
        )
    )


@router.post("/{room_id}/roles/random")
async def random_roles(
    room_id: str,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(
        await room_service.random_roles(db, _parse_id(room_id, "房间不存在"), user)
    )


@router.post("/{room_id}/start")
async def start_room(
    room_id: str,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(
        await room_service.start_room(db, _parse_id(room_id, "房间不存在"), user)
    )


@router.post("/{room_id}/kick")
async def kick_member(
    room_id: str,
    payload: RoomKickRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(
        await room_service.kick_member(
            db,
            _parse_id(room_id, "房间不存在"),
            user,
            payload.userId,
        )
    )


@router.post("/{room_id}/visibility")
async def set_room_visibility(
    room_id: str,
    payload: RoomVisibilityRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(
        await room_service.set_room_visibility(
            db,
            _parse_id(room_id, "房间不存在"),
            user,
            payload.isPublic,
        )
    )


@router.post("/{room_id}/next-phase")
async def next_phase(
    room_id: str,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(
        await room_service.next_phase(db, _parse_id(room_id, "房间不存在"), user)
    )


@router.post("/{room_id}/search")
async def search_clue(
    room_id: str,
    payload: RoomSearchRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(
        await room_service.search_clue(
            db,
            _parse_id(room_id, "房间不存在"),
            user,
            payload.target,
        )
    )


@router.post("/{room_id}/searches/{search_id}/share")
async def share_search(
    room_id: str,
    search_id: str,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(
        await room_service.share_search(
            db,
            _parse_id(room_id, "房间不存在"),
            _parse_id(search_id, "搜证记录不存在"),
            user,
        )
    )


@router.post("/{room_id}/tasks/{task_id}")
async def toggle_task(
    room_id: str,
    task_id: str,
    payload: RoomTaskRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(
        await room_service.toggle_task(
            db,
            _parse_id(room_id, "房间不存在"),
            _parse_id(task_id, "任务不存在"),
            user,
            payload.completed,
        )
    )


@router.post("/{room_id}/votes/{vote_id}")
async def vote(
    room_id: str,
    vote_id: str,
    payload: RoomVoteRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(
        await room_service.vote(
            db,
            _parse_id(room_id, "房间不存在"),
            _parse_id(vote_id, "投票题不存在"),
            user,
            payload.targetCharacterId,
        )
    )
