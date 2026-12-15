from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.core.config import settings
from app.schemas.c_end import PhoneBindRequest, WechatLoginRequest
from app.services.c_end_auth import bind_phone, create_user_token, login, user_summary
from app.utils.response import ok

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
async def wechat_login(payload: WechatLoginRequest, db: DbSession) -> dict:
    user, is_new = await login(db, payload.code)
    return ok(
        {
            "token": create_user_token(user),
            "expiresIn": settings.access_token_expire_minutes * 60,
            "isNewUser": is_new,
            "user": user_summary(user),
        }
    )


@router.post("/phone")
async def bind_phone_number(
    payload: PhoneBindRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    updated = await bind_phone(db, user, payload.code)
    return ok(user_summary(updated))
