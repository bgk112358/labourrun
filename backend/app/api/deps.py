from typing import Annotated, Any

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.core.security import decode_token
from app.db.session import get_db
from app.models import User

DbSession = Annotated[AsyncSession, Depends(get_db)]

bearer_scheme = HTTPBearer(auto_error=False)


async def get_token_payload(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer_scheme)
    ],
) -> dict[str, Any]:
    if credentials is None:
        raise AppError(40001, "未登录或登录已过期", http_status=401)
    return decode_token(credentials.credentials)


async def get_current_user_id(
    payload: Annotated[dict[str, Any], Depends(get_token_payload)],
) -> str:
    subject = payload.get("sub")
    if not subject:
        raise AppError(40001, "登录凭证无效", http_status=401)
    return str(subject)


async def _user_from_payload(db: AsyncSession, payload: dict[str, Any]) -> User | None:
    if payload.get("type") != "user":
        return None
    try:
        user_id = int(payload.get("sub"))
    except (TypeError, ValueError):
        return None
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        return None
    if user.status != 1:
        raise AppError(40006, "账号已被禁用", http_status=403)
    return user


async def get_current_user(
    db: DbSession,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer_scheme)
    ],
) -> User:
    if credentials is None:
        raise AppError(40001, "未登录或登录已过期", http_status=401)
    payload = decode_token(credentials.credentials)
    user = await _user_from_payload(db, payload)
    if user is None:
        raise AppError(40001, "登录凭证无效", http_status=401)
    return user


async def get_optional_user(
    db: DbSession,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer_scheme)
    ],
) -> User | None:
    if credentials is None:
        return None
    try:
        payload = decode_token(credentials.credentials)
    except AppError:
        return None
    try:
        return await _user_from_payload(db, payload)
    except AppError:
        # 可选鉴权接口遇到禁用账号按匿名处理
        return None


CurrentUser = Annotated[User, Depends(get_current_user)]
OptionalUser = Annotated[User | None, Depends(get_optional_user)]
