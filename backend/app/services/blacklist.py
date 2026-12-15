import re
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import BlacklistEntry

PHONE_RE = re.compile(r"^1[3-9]\d{9}$")


def normalize_phone(value: str | None) -> str | None:
    if not value:
        return None
    digits = re.sub(r"[\s-]", "", value.strip())
    if digits.startswith("+86"):
        digits = digits[3:]
    return digits or None


def normalize_name(value: str | None) -> str | None:
    if not value:
        return None
    name = " ".join(value.strip().split())
    return name or None


def normalize_value(entry_type: str, value: str) -> str:
    if entry_type == "phone":
        phone = normalize_phone(value)
        if not phone or not PHONE_RE.fullmatch(phone):
            raise ValueError("手机号格式不正确")
        return phone
    if entry_type == "name":
        name = normalize_name(value)
        if not name:
            raise ValueError("姓名不能为空")
        return name[:100]
    raise ValueError("黑名单类型不支持")


def blacklist_dict(entry: BlacklistEntry) -> dict[str, Any]:
    return {
        "id": str(entry.id),
        "type": entry.type,
        "value": entry.value,
        "reason": entry.reason,
        "status": entry.status,
        "createdBy": {
            "id": str(entry.creator.id) if entry.creator else None,
            "name": (
                entry.creator.real_name or entry.creator.username
                if entry.creator
                else None
            ),
        },
        "createdAt": entry.created_at.isoformat() if entry.created_at else None,
    }


async def active_entries(session: AsyncSession) -> list[BlacklistEntry]:
    result = await session.execute(
        select(BlacklistEntry).where(BlacklistEntry.status == 1)
    )
    return list(result.scalars().all())


async def match_blacklist(
    session: AsyncSession,
    phones: set[str] | list[str],
    names: set[str] | list[str],
) -> BlacklistEntry | None:
    phone_values = {item for item in (normalize_phone(p) for p in phones) if item}
    name_values = {item for item in (normalize_name(n) for n in names) if item}
    if not phone_values and not name_values:
        return None

    conditions = []
    if phone_values:
        conditions.append(
            (BlacklistEntry.type == "phone")
            & BlacklistEntry.value.in_(phone_values)
        )
    if name_values:
        conditions.append(
            (BlacklistEntry.type == "name")
            & BlacklistEntry.value.in_(name_values)
        )
    if not conditions:
        return None
    result = await session.execute(
        select(BlacklistEntry)
        .where(BlacklistEntry.status == 1, or_(*conditions))
        .limit(1)
    )
    return result.scalar_one_or_none()
