from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.admin.deps import require_permission
from app.api.deps import DbSession
from app.core.exceptions import AppError
from app.models import AdminUser
from app.services import buzzer as buzzer_service
from app.utils.response import ok

router = APIRouter(prefix="/buzzer", tags=["admin-buzzer"])

BuzzerAdmin = Annotated[AdminUser, Depends(require_permission("buzzer:manage"))]


def _id(value: str, message: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, message) from exc


@router.get("/channels")
async def channels(
    db: DbSession,
    admin: BuzzerAdmin,
    status: str | None = Query(default=None, max_length=20),
    keyword: str | None = Query(default=None, max_length=50),
) -> dict:
    del admin
    return ok({"list": await buzzer_service.admin_list_channels(db, status=status, keyword=keyword)})


@router.get("/channels/{channel_id}")
async def channel_detail(channel_id: str, db: DbSession, admin: BuzzerAdmin) -> dict:
    del admin
    return ok(await buzzer_service.admin_channel_detail(db, _id(channel_id, "频道不存在")))


@router.post("/channels/{channel_id}/destroy-request")
async def destroy_request(channel_id: str, db: DbSession, admin: BuzzerAdmin) -> dict:
    admin_name = getattr(admin, "real_name", None) or getattr(admin, "username", "") or "管理员"
    return ok(await buzzer_service.admin_request_destroy(db, _id(channel_id, "频道不存在"), admin_name))


@router.post("/channels/{channel_id}/destroy-cancel")
async def destroy_cancel(channel_id: str, db: DbSession, admin: BuzzerAdmin) -> dict:
    del admin
    return ok(await buzzer_service.admin_cancel_destroy(db, _id(channel_id, "频道不存在")))
