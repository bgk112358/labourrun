from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbSession, OptionalUser
from app.core.exceptions import AppError
from app.schemas.c_end_script import SoloSubmitRequest
from app.services import c_end_scripts as script_service
from app.utils.response import ok

router = APIRouter(prefix="/scripts", tags=["scripts"])


def _script_id(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, "剧本不存在或已下架") from exc


@router.get("")
async def scripts(
    db: DbSession,
    user: OptionalUser,
    game_mode: str | None = Query(default="multi", alias="gameMode"),
    keyword: str | None = Query(default=None, max_length=50),
    difficulty: str | None = Query(default=None, max_length=20),
    players: str | None = Query(default=None, max_length=10),
    tag: str | None = Query(default=None, max_length=20),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50, alias="pageSize"),
) -> dict:
    return ok(
        await script_service.list_published_scripts(
            db,
            game_mode=game_mode,
            keyword=keyword,
            difficulty=difficulty,
            players=players,
            tag=tag,
            page=page,
            page_size=page_size,
            user=user,
        )
    )


@router.get("/{script_id}")
async def script_detail(
    script_id: str,
    db: DbSession,
    user: OptionalUser,
) -> dict:
    return ok(
        await script_service.get_published_script(db, _script_id(script_id), user)
    )


@router.post("/{script_id}/solo/submit")
async def solo_submit(
    script_id: str,
    payload: SoloSubmitRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(
        await script_service.submit_solo_answer(
            db,
            _script_id(script_id),
            user,
            payload.answers,
        )
    )
