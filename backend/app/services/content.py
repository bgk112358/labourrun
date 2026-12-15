from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models import Banner, Notice
from app.utils.snowflake import next_id


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def banner_dict(banner: Banner) -> dict[str, Any]:
    return {
        "id": str(banner.id),
        "imageUrl": banner.image_url,
        "linkType": banner.link_type,
        "linkValue": banner.link_value,
        "sort": banner.sort,
        "status": banner.status,
        "startAt": _dt(banner.start_at),
        "endAt": _dt(banner.end_at),
        "createdAt": _dt(banner.created_at),
        "updatedAt": _dt(banner.updated_at),
    }


def notice_dict(notice: Notice) -> dict[str, Any]:
    return {
        "id": str(notice.id),
        "title": notice.title,
        "content": notice.content,
        "type": notice.type,
        "sort": notice.sort,
        "status": notice.status,
        "publishedAt": _dt(notice.published_at),
        "createdAt": _dt(notice.created_at),
        "updatedAt": _dt(notice.updated_at),
    }


def _validate_banner(
    link_type: str,
    link_value: str | None,
    start_at: datetime | None,
    end_at: datetime | None,
) -> str | None:
    if link_type == "none":
        return None
    if not link_value or not link_value.strip():
        raise AppError(40003, "请填写跳转目标")
    if start_at and end_at and start_at > end_at:
        raise AppError(40003, "生效开始时间不能晚于结束时间")
    return link_value.strip()


async def list_banners(session: AsyncSession) -> list[dict[str, Any]]:
    result = await session.execute(
        select(Banner).order_by(Banner.sort.asc(), Banner.id.desc())
    )
    return [banner_dict(item) for item in result.scalars().all()]


async def create_banner(session: AsyncSession, payload: dict[str, Any]) -> dict[str, Any]:
    link_value = _validate_banner(
        payload.get("linkType", "none"),
        payload.get("linkValue"),
        payload.get("startAt"),
        payload.get("endAt"),
    )
    banner = Banner(
        id=next_id(),
        image_url=payload["imageUrl"],
        link_type=payload.get("linkType", "none"),
        link_value=link_value,
        sort=payload.get("sort", 0),
        status=payload.get("status", 1),
        start_at=payload.get("startAt"),
        end_at=payload.get("endAt"),
    )
    session.add(banner)
    await session.commit()
    await session.refresh(banner)
    return banner_dict(banner)


async def update_banner(
    session: AsyncSession, banner_id: int, payload: dict[str, Any]
) -> dict[str, Any]:
    banner = await session.get(Banner, banner_id)
    if banner is None:
        raise AppError(40401, "Banner 不存在")
    data = {key: value for key, value in payload.items() if key in payload}
    link_type = data.get("linkType", banner.link_type)
    link_value = data.get("linkValue", banner.link_value)
    start_at = data.get("startAt", banner.start_at)
    end_at = data.get("endAt", banner.end_at)
    if "linkType" in payload or "linkValue" in payload:
        link_value = _validate_banner(link_type, link_value, start_at, end_at)
    for key, attr in {
        "imageUrl": "image_url",
        "linkType": "link_type",
        "sort": "sort",
        "status": "status",
        "startAt": "start_at",
        "endAt": "end_at",
    }.items():
        if key in payload:
            setattr(banner, attr, data[key])
    banner.link_value = link_value
    await session.commit()
    await session.refresh(banner)
    return banner_dict(banner)


async def delete_banner(session: AsyncSession, banner_id: int) -> None:
    banner = await session.get(Banner, banner_id)
    if banner is None:
        raise AppError(40401, "Banner 不存在")
    await session.delete(banner)
    await session.commit()


async def list_notices(session: AsyncSession) -> list[dict[str, Any]]:
    result = await session.execute(
        select(Notice).order_by(Notice.sort.asc(), Notice.published_at.desc(), Notice.id.desc())
    )
    return [notice_dict(item) for item in result.scalars().all()]


async def create_notice(session: AsyncSession, payload: dict[str, Any]) -> dict[str, Any]:
    now = datetime.now()
    notice = Notice(
        id=next_id(),
        title=payload["title"],
        content=payload["content"],
        type=payload.get("type", "scroll"),
        sort=payload.get("sort", 0),
        status=payload.get("status", 1),
        published_at=payload.get("publishedAt")
        or (now if payload.get("status", 1) == 1 else None),
    )
    session.add(notice)
    await session.commit()
    await session.refresh(notice)
    return notice_dict(notice)


async def update_notice(
    session: AsyncSession, notice_id: int, payload: dict[str, Any]
) -> dict[str, Any]:
    notice = await session.get(Notice, notice_id)
    if notice is None:
        raise AppError(40401, "公告不存在")
    for key, attr in {
        "title": "title",
        "content": "content",
        "type": "type",
        "sort": "sort",
        "status": "status",
        "publishedAt": "published_at",
    }.items():
        if key in payload:
            setattr(notice, attr, payload[key])
    if payload.get("status") == 1 and notice.published_at is None:
        notice.published_at = datetime.now()
    await session.commit()
    await session.refresh(notice)
    return notice_dict(notice)


async def delete_notice(session: AsyncSession, notice_id: int) -> None:
    notice = await session.get(Notice, notice_id)
    if notice is None:
        raise AppError(40401, "公告不存在")
    await session.delete(notice)
    await session.commit()
