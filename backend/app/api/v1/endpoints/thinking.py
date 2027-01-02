from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.schemas.thinking import ThinkingTrainingRequest
from app.services import thinking as thinking_service
from app.utils.response import ok

router = APIRouter(prefix="/thinking", tags=["thinking"])


@router.post("/training")
async def record_training(
    payload: ThinkingTrainingRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(await thinking_service.record_training(db, user, payload))


@router.get("/mine")
async def my_training(db: DbSession, user: CurrentUser) -> dict:
    return ok(await thinking_service.list_my_training(db, user))
