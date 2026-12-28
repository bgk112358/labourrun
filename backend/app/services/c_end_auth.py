import re
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.security import create_access_token
from app.models import User
from app.services.wechat import get_phone_number, jscode2session
from app.utils.snowflake import next_id

PHONE_RE = re.compile(r"^1[3-9]\d{9}$")
DEV_PHONE_PREFIX = "dev:phone:"


def user_summary(user: User) -> dict[str, Any]:
    return {
        "id": str(user.id),
        "nickname": user.nickname,
        "avatarUrl": user.avatar_url,
        "phone": user.phone,
        "realName": user.real_name,
        "memberNo": user.member_no,
        "phoneBound": bool(user.phone),
        "memberNoProvided": bool(user.member_no),
        "createdAt": user.created_at.isoformat() if user.created_at else None,
    }


def create_user_token(user: User) -> str:
    return create_access_token(
        str(user.id),
        token_type="user",
        expires_minutes=settings.access_token_expire_minutes,
    )


def _dev_login_allowed() -> bool:
    return settings.app_env in {"dev", "test"} or settings.dev_login_enabled


async def login(session: AsyncSession, code: str) -> tuple[User, bool]:
    code = code.strip()
    if not code:
        raise AppError(40003, "code 不能为空")

    if _dev_login_allowed() and code.startswith("dev:"):
        openid = code[:64]
        unionid = None
    else:
        info = await jscode2session(code)
        openid = str(info["openid"])
        unionid = info.get("unionid")

    result = await session.execute(select(User).where(User.openid == openid))
    user = result.scalar_one_or_none()
    is_new = user is None
    now = datetime.now()

    if user is None:
        user = User(
            id=next_id(),
            openid=openid,
            unionid=unionid,
            nickname="微信用户",
            status=1,
            last_login_at=now,
        )
        session.add(user)
    else:
        if user.status != 1:
            raise AppError(40006, "账号已被禁用", http_status=403)
        if unionid and user.unionid != unionid:
            user.unionid = unionid
        user.last_login_at = now
        if not user.nickname:
            user.nickname = "微信用户"

    await session.commit()
    await session.refresh(user)
    return user, is_new


async def bind_phone(session: AsyncSession, user: User, code: str) -> User:
    code = code.strip()
    if not code:
        raise AppError(40003, "code 不能为空")

    if _dev_login_allowed() and code.startswith(DEV_PHONE_PREFIX):
        phone = code[len(DEV_PHONE_PREFIX) :]
    else:
        phone = await get_phone_number(code)

    if not PHONE_RE.fullmatch(phone):
        raise AppError(40003, "手机号格式不正确")

    user.phone = phone
    await session.commit()
    await session.refresh(user)
    return user
