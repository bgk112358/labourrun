from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AdminUser, SystemConfig
from app.utils.snowflake import next_id

PUBLIC_ROOM_CONFIG_KEY = "script.public_room_enabled"
PUBLIC_ROOM_CONFIG_DESCRIPTION = "剧本杀公开房间功能总开关：1开启 0关闭"


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def parse_enabled(value: str | None, default: bool = True) -> bool:
    if value is None:
        return default
    text = str(value).strip().lower()
    if text in {"0", "false", "off", "no", "disabled"}:
        return False
    if text in {"1", "true", "on", "yes", "enabled"}:
        return True
    return default


async def _get_config(session: AsyncSession) -> SystemConfig | None:
    return await session.scalar(
        select(SystemConfig).where(SystemConfig.config_key == PUBLIC_ROOM_CONFIG_KEY)
    )


async def is_public_room_enabled(session: AsyncSession) -> bool:
    config = await _get_config(session)
    if config is None:
        return True
    return parse_enabled(config.config_value, default=True)


async def get_public_room_state(session: AsyncSession) -> dict[str, Any]:
    config = await _get_config(session)
    enabled = parse_enabled(config.config_value, default=True) if config else True
    return {
        "publicRoomEnabled": enabled,
        "updatedAt": _dt(config.updated_at) if config else None,
    }


async def set_public_room_enabled(
    session: AsyncSession,
    admin: AdminUser,
    enabled: bool,
) -> dict[str, Any]:
    config = await _get_config(session)
    value = "1" if enabled else "0"
    if config is None:
        config = SystemConfig(
            id=next_id(),
            config_key=PUBLIC_ROOM_CONFIG_KEY,
            config_value=value,
            description=PUBLIC_ROOM_CONFIG_DESCRIPTION,
        )
        session.add(config)
    else:
        config.config_value = value
        config.updated_at = datetime.now()
    await session.commit()
    await session.refresh(config)
    return {
        "publicRoomEnabled": bool(enabled),
        "updatedAt": _dt(config.updated_at),
    }
