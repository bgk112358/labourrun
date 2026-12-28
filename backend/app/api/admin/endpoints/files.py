from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile

from app.api.admin.deps import require_any_permission, require_permission
from app.models import AdminUser
from app.services.uploads import (
    save_activity_image,
    save_banner,
    save_cover,
    save_display_image,
    save_script_clue_image,
    save_script_cover,
)
from app.utils.response import ok

router = APIRouter(prefix="/files", tags=["admin-files"])

UploadPermission = Annotated[AdminUser, Depends(require_permission("file:upload"))]
ContentUploadPermission = Annotated[
    AdminUser, Depends(require_permission("content:manage"))
]
ScriptUploadPermission = Annotated[
    AdminUser, Depends(require_any_permission("script:manage", "file:upload"))
]


@router.post("/cover")
async def upload_cover(
    admin: UploadPermission,
    file: Annotated[UploadFile, File()],
) -> dict:
    return ok(await save_cover(file))


@router.post("/activity-image")
async def upload_activity_image(
    admin: UploadPermission,
    file: Annotated[UploadFile, File()],
) -> dict:
    return ok(await save_activity_image(file))


@router.post("/display-image")
async def upload_display_image(
    admin: UploadPermission,
    file: Annotated[UploadFile, File()],
) -> dict:
    return ok(await save_display_image(file))


@router.post("/banner")
async def upload_banner(
    admin: ContentUploadPermission,
    file: Annotated[UploadFile, File()],
) -> dict:
    return ok(await save_banner(file))


@router.post("/script-cover")
async def upload_script_cover(
    admin: ScriptUploadPermission,
    file: Annotated[UploadFile, File()],
) -> dict:
    return ok(await save_script_cover(file))


@router.post("/script-clue-image")
async def upload_script_clue_image(
    admin: ScriptUploadPermission,
    file: Annotated[UploadFile, File()],
) -> dict:
    return ok(await save_script_clue_image(file))
