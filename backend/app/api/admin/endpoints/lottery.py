from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.admin.deps import require_permission
from app.api.deps import DbSession
from app.models import AdminUser
from app.schemas.lottery import LotteryDrawRequest
from app.services.lottery import draw_lottery, get_lottery_state
from app.utils.response import ok

router = APIRouter(prefix="/lotteries", tags=["admin-lottery"])

LotteryAdmin = Annotated[AdminUser, Depends(require_permission("lottery:manage"))]


@router.get("/{activity_id}")
async def lottery_state(
    activity_id: int, db: DbSession, admin: LotteryAdmin
) -> dict:
    return ok(await get_lottery_state(db, admin, activity_id))


@router.post("/{activity_id}/draw")
async def lottery_draw(
    activity_id: int,
    payload: LotteryDrawRequest,
    db: DbSession,
    admin: LotteryAdmin,
) -> dict:
    return ok(
        await draw_lottery(
            db, admin, activity_id, session_id=payload.sessionId
        )
    )
