from datetime import datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models import ThinkingTrainingRecord, User
from app.schemas.thinking import ThinkingTrainingRequest
from app.utils.snowflake import next_id

LEVEL_TEXT = {
    "beginner": "初阶",
    "middle": "中阶",
    "advanced": "高阶",
}


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _total_seconds(user_id: int):
    return select(
        func.coalesce(func.sum(ThinkingTrainingRecord.duration_seconds), 0)
    ).where(ThinkingTrainingRecord.user_id == user_id)


async def record_training(
    session: AsyncSession, user: User, payload: ThinkingTrainingRequest
) -> dict[str, Any]:
    record = ThinkingTrainingRecord(
        id=next_id(),
        user_id=user.id,
        level=payload.level,
        duration_seconds=payload.durationSeconds,
        created_at=datetime.now(),
    )
    session.add(record)
    await session.commit()
    await session.refresh(record)
    total = await session.scalar(_total_seconds(user.id))
    return {
        "id": str(record.id),
        "level": record.level,
        "levelText": LEVEL_TEXT.get(record.level, record.level),
        "durationSeconds": record.duration_seconds,
        "createdAt": _dt(record.created_at),
        "totalDurationSeconds": int(total or 0),
    }


async def list_my_training(session: AsyncSession, user: User) -> dict[str, Any]:
    total_sessions = int(
        await session.scalar(
            select(func.count())
            .select_from(ThinkingTrainingRecord)
            .where(ThinkingTrainingRecord.user_id == user.id)
        )
        or 0
    )
    total_seconds = int(await session.scalar(_total_seconds(user.id)) or 0)
    rows = await session.execute(
        select(ThinkingTrainingRecord)
        .where(ThinkingTrainingRecord.user_id == user.id)
        .order_by(
            ThinkingTrainingRecord.created_at.desc(),
            ThinkingTrainingRecord.id.desc(),
        )
        .limit(10)
    )
    recent = [
        {
            "id": str(item.id),
            "level": item.level,
            "levelText": LEVEL_TEXT.get(item.level, item.level),
            "durationSeconds": item.duration_seconds,
            "createdAt": _dt(item.created_at),
        }
        for item in rows.scalars().all()
    ]
    return {
        "totalSessions": total_sessions,
        "totalDurationSeconds": total_seconds,
        "list": recent,
    }


async def list_admin_records(
    session: AsyncSession,
    *,
    page: int,
    page_size: int,
    keyword: str | None = None,
    level: str | None = None,
) -> dict[str, Any]:
    total_sessions = int(
        await session.scalar(
            select(func.count()).select_from(ThinkingTrainingRecord)
        )
        or 0
    )
    total_users = int(
        await session.scalar(
            select(func.count(func.distinct(ThinkingTrainingRecord.user_id)))
        )
        or 0
    )
    total_duration = int(
        await session.scalar(
            select(func.coalesce(func.sum(ThinkingTrainingRecord.duration_seconds), 0))
        )
        or 0
    )
    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    today_duration = int(
        await session.scalar(
            select(func.coalesce(func.sum(ThinkingTrainingRecord.duration_seconds), 0)).where(
                ThinkingTrainingRecord.created_at >= today_start
            )
        )
        or 0
    )
    level_rows = await session.execute(
        select(
            ThinkingTrainingRecord.level,
            func.count(),
            func.coalesce(func.sum(ThinkingTrainingRecord.duration_seconds), 0),
        ).group_by(ThinkingTrainingRecord.level)
    )
    level_stats = {
        row_level: {"sessions": int(count), "durationSeconds": int(duration)}
        for row_level, count, duration in level_rows.all()
    }
    level_distribution = [
        {
            "level": key,
            "levelText": text,
            "sessions": level_stats.get(key, {}).get("sessions", 0),
            "durationSeconds": level_stats.get(key, {}).get("durationSeconds", 0),
        }
        for key, text in LEVEL_TEXT.items()
    ]

    filters = []
    if keyword and keyword.strip():
        token = f"%{keyword.strip()}%"
        filters.append(
            or_(
                User.nickname.like(token),
                User.real_name.like(token),
                User.phone.like(token),
            )
        )
    if level and level != "all":
        if level not in LEVEL_TEXT:
            raise AppError(40003, "训练阶段参数不合法")
        filters.append(ThinkingTrainingRecord.level == level)

    total = int(
        await session.scalar(
            select(func.count())
            .select_from(ThinkingTrainingRecord)
            .join(User, User.id == ThinkingTrainingRecord.user_id)
            .where(*filters)
        )
        or 0
    )
    rows = await session.execute(
        select(ThinkingTrainingRecord, User)
        .join(User, User.id == ThinkingTrainingRecord.user_id)
        .where(*filters)
        .order_by(
            ThinkingTrainingRecord.created_at.desc(),
            ThinkingTrainingRecord.id.desc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = []
    for record, user in rows.all():
        items.append(
            {
                "id": str(record.id),
                "userId": str(user.id),
                "nickname": user.nickname or "微信用户",
                "realName": user.real_name,
                "phone": user.phone,
                "level": record.level,
                "levelText": LEVEL_TEXT.get(record.level, record.level),
                "durationSeconds": record.duration_seconds,
                "createdAt": _dt(record.created_at),
            }
        )
    return {
        "list": items,
        "page": page,
        "pageSize": page_size,
        "total": total,
        "stats": {
            "totalSessions": total_sessions,
            "totalUsers": total_users,
            "totalDurationSeconds": total_duration,
            "todayDurationSeconds": today_duration,
            "levelDistribution": level_distribution,
        },
    }
