from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.schemas.c_end import UserUpdateRequest
from app.services.c_end_auth import user_summary
from app.utils.response import ok

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me")
async def get_me(user: CurrentUser) -> dict:
    return ok(user_summary(user))


@router.put("/me")
async def update_me(
    payload: UserUpdateRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    data = payload.model_dump(exclude_unset=True)
    if "nickname" in data:
        user.nickname = data["nickname"]
    if "avatarUrl" in data:
        user.avatar_url = data["avatarUrl"]
    if "realName" in data:
        user.real_name = data["realName"]
    if "memberNo" in data:
        user.member_no = data["memberNo"] or None
    if "phone" in data:
        user.phone = data["phone"] or None
    await db.commit()
    await db.refresh(user)
    return ok(user_summary(user))
