from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile

from app.api.admin.deps import require_permission
from app.models import AdminUser
from app.services.uploads import save_banner, save_cover
from app.utils.response import ok

router = APIRouter(prefix="/files", tags=["admin-files"])

UploadPermission = Annotated[AdminUser, Depends(require_permission("file:upload"))]
ContentUploadPermission = Annotated[
    AdminUser, Depends(require_permission("content:manage"))
]


@router.post("/cover")
async def upload_cover(
    admin: UploadPermission,
    file: Annotated[UploadFile, File()],
) -> dict:
    return ok(await save_cover(file))


@router.post("/banner")
async def upload_banner(
    admin: ContentUploadPermission,
    file: Annotated[UploadFile, File()],
) -> dict:
    return ok(await save_banner(file))
