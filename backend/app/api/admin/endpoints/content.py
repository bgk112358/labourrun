from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.admin.deps import require_permission
from app.api.deps import DbSession
from app.core.exceptions import AppError
from app.models import AdminUser
from app.schemas.content import (
    BannerCreateRequest,
    BannerUpdateRequest,
    NoticeCreateRequest,
    NoticeUpdateRequest,
)
from app.services import content as content_service
from app.utils.response import ok

router = APIRouter(prefix="/content", tags=["admin-content"])

ContentAdmin = Annotated[AdminUser, Depends(require_permission("content:manage"))]


def _parse_id(value: str, message: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, message) from exc


@router.get("/banners")
async def banners(db: DbSession, admin: ContentAdmin) -> dict:
    return ok(await content_service.list_banners(db))


@router.post("/banners")
async def create_banner(
    payload: BannerCreateRequest, db: DbSession, admin: ContentAdmin
) -> dict:
    return ok(await content_service.create_banner(db, payload.model_dump()))


@router.put("/banners/{banner_id}")
async def update_banner(
    banner_id: str,
    payload: BannerUpdateRequest,
    db: DbSession,
    admin: ContentAdmin,
) -> dict:
    return ok(
        await content_service.update_banner(
            db,
            _parse_id(banner_id, "Banner 不存在"),
            payload.model_dump(exclude_unset=True),
        )
    )


@router.delete("/banners/{banner_id}")
async def delete_banner(
    banner_id: str, db: DbSession, admin: ContentAdmin
) -> dict:
    await content_service.delete_banner(db, _parse_id(banner_id, "Banner 不存在"))
    return ok({"success": True})


@router.get("/notices")
async def notices(db: DbSession, admin: ContentAdmin) -> dict:
    return ok(await content_service.list_notices(db))


@router.post("/notices")
async def create_notice(
    payload: NoticeCreateRequest, db: DbSession, admin: ContentAdmin
) -> dict:
    return ok(await content_service.create_notice(db, payload.model_dump()))


@router.put("/notices/{notice_id}")
async def update_notice(
    notice_id: str,
    payload: NoticeUpdateRequest,
    db: DbSession,
    admin: ContentAdmin,
) -> dict:
    return ok(
        await content_service.update_notice(
            db,
            _parse_id(notice_id, "公告不存在"),
            payload.model_dump(exclude_unset=True),
        )
    )


@router.delete("/notices/{notice_id}")
async def delete_notice(
    notice_id: str, db: DbSession, admin: ContentAdmin
) -> dict:
    await content_service.delete_notice(db, _parse_id(notice_id, "公告不存在"))
    return ok({"success": True})
