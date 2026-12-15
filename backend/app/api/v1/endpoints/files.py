from typing import Annotated

from fastapi import APIRouter, File, UploadFile

from app.api.deps import CurrentUser
from app.services.uploads import save_avatar, save_form_file
from app.utils.response import ok

router = APIRouter(prefix="/files", tags=["files"])


@router.post("/avatar")
async def upload_avatar(
    user: CurrentUser,
    file: Annotated[UploadFile, File()],
) -> dict:
    return ok(await save_avatar(file))


@router.post("/form")
async def upload_form_file(
    user: CurrentUser,
    file: Annotated[UploadFile, File()],
) -> dict:
    return ok(await save_form_file(file))
