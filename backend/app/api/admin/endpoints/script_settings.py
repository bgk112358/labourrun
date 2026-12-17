from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.admin.deps import require_any_permission, require_permission
from app.api.deps import DbSession
from app.models import AdminUser
from app.services import script_settings as settings_service
from app.utils.response import ok

router = APIRouter(prefix="/script-settings", tags=["admin-script-settings"])

SettingsReadAdmin = Annotated[
    AdminUser, Depends(require_any_permission("script:list", "script:manage"))
]
SettingsManageAdmin = Annotated[
    AdminUser, Depends(require_permission("script:manage"))
]


class PublicRoomSettingRequest(BaseModel):
    enabled: bool


@router.get("/public-room")
async def get_public_room_setting(
    db: DbSession,
    admin: SettingsReadAdmin,
) -> dict:
    return ok(await settings_service.get_public_room_state(db))


@router.put("/public-room")
async def update_public_room_setting(
    payload: PublicRoomSettingRequest,
    db: DbSession,
    admin: SettingsManageAdmin,
) -> dict:
    return ok(
        await settings_service.set_public_room_enabled(db, admin, payload.enabled)
    )
