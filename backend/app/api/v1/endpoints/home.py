from datetime import datetime

from fastapi import APIRouter
from sqlalchemy import or_, select

from app.api.deps import DbSession
from app.models import Banner, Category, Notice
from app.utils.response import ok

router = APIRouter(tags=["home"])


@router.get("/home")
async def home(db: DbSession) -> dict:
    now = datetime.now()
    banners = await db.execute(
        select(Banner)
        .where(
            Banner.status == 1,
            or_(Banner.start_at.is_(None), Banner.start_at <= now),
            or_(Banner.end_at.is_(None), Banner.end_at >= now),
        )
        .order_by(Banner.sort.asc(), Banner.id.desc())
    )
    notices = await db.execute(
        select(Notice)
        .where(
            Notice.status == 1,
            or_(Notice.published_at.is_(None), Notice.published_at <= now),
        )
        .order_by(Notice.sort.asc(), Notice.published_at.desc(), Notice.id.desc())
    )
    categories = await db.execute(
        select(Category).where(Category.status == 1).order_by(Category.sort.asc())
    )
    return ok(
        {
            "banners": [
                {
                    "id": str(item.id),
                    "imageUrl": item.image_url,
                    "linkType": item.link_type,
                    "linkValue": item.link_value,
                }
                for item in banners.scalars().all()
            ],
            "notices": [
                {
                    "id": str(item.id),
                    "title": item.title,
                    "content": item.content,
                    "type": item.type,
                    "publishedAt": item.published_at.isoformat()
                    if item.published_at
                    else None,
                    "updatedAt": item.updated_at.isoformat()
                    if item.updated_at
                    else None,
                }
                for item in notices.scalars().all()
            ],
            "categories": [
                {
                    "id": str(item.id),
                    "name": item.name,
                    "iconUrl": item.icon_url,
                }
                for item in categories.scalars().all()
            ],
            "serverTime": now.isoformat(),
        }
    )
