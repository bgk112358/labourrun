from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.schemas.c_end import MessageSubscriptionRequest
from app.services import messages as message_service
from app.utils.response import ok

router = APIRouter(prefix="/messages", tags=["messages"])


@router.get("/config")
async def message_config(db: DbSession) -> dict:
    return ok(await message_service.get_public_config(db))


@router.post("/subscriptions")
async def record_subscriptions(
    payload: MessageSubscriptionRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(
        await message_service.record_subscriptions(
            db,
            user,
            payload.activityId,
            list(payload.acceptedTypes),
        )
    )
