"""玄武解签与周公解梦服务。"""

import re
import secrets
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models import DreamEntry, FortuneSign, User
from app.schemas.divination import (
    DreamAnalyzeRequest,
    DreamEntrySaveRequest,
    FortuneDrawRequest,
    FortuneSignUpdateRequest,
)
from app.services.divination import DISCLAIMER, _create_record
from app.utils.snowflake import next_id

ALIAS_SPLIT_RE = re.compile(r"[,，、;；\s]+")
MAX_DREAM_MATCH = 5
HOT_DREAM_LIMIT = 12


def _clean(text: Any) -> str:
    return str(text or "").strip()


def sign_dict(item: FortuneSign, admin: bool = False) -> dict[str, Any]:
    poem_lines = [line.strip() for line in (item.poem or "").splitlines() if line.strip()]
    data: dict[str, Any] = {
        "signNo": item.sign_no,
        "title": item.title,
        "level": item.level,
        "story": item.story or "",
        "poem": item.poem or "",
        "poemLines": poem_lines,
        "meaning": item.meaning or "",
        "advice": item.advice or "",
        "keywords": item.keywords or "",
    }
    if admin:
        data["updatedAt"] = item.updated_at.isoformat() if item.updated_at else None
    return data


def dream_dict(item: DreamEntry, admin: bool = False) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": str(item.id),
        "keyword": item.keyword,
        "aliases": item.aliases or "",
        "category": item.category,
        "luck": item.luck,
        "title": item.title,
        "traditional": item.traditional,
        "psychology": item.psychology,
        "advice": item.advice or "",
        "sort": item.sort,
        "status": bool(item.status),
    }
    if admin:
        data["updatedAt"] = item.updated_at.isoformat() if item.updated_at else None
    return data


async def draw_fortune(session: AsyncSession, user: User, payload: FortuneDrawRequest) -> dict[str, Any]:
    signs = list((await session.execute(select(FortuneSign).order_by(FortuneSign.sign_no.asc()))).scalars().all())
    if not signs:
        raise AppError(50000, "签文尚未配置")
    sign = secrets.SystemRandom().choice(signs)
    question = (payload.question or "").strip() or None
    result: dict[str, Any] = {
        "kind": "fortune",
        **sign_dict(sign),
        "question": question,
        "methodText": "静心摇签",
        "disclaimer": DISCLAIMER,
    }
    title = f"第{sign.sign_no}签 · {sign.title}"
    record = await _create_record(
        session,
        user.id,
        "fortune",
        title,
        question,
        {"signNo": sign.sign_no, "question": question},
        result,
    )
    result["recordId"] = str(record.id)
    return result


def _entry_words(entry: DreamEntry) -> list[str]:
    words: list[str] = []
    raw = [entry.keyword, *(ALIAS_SPLIT_RE.split(entry.aliases or ""))]
    for word in raw:
        cleaned = (word or "").strip()
        if cleaned and cleaned not in words:
            words.append(cleaned)
    words.sort(key=len, reverse=True)
    return words


def match_dream_entries(text: str, entries: list[DreamEntry]) -> list[tuple[DreamEntry, str, int]]:
    candidates: list[tuple[DreamEntry, str, int]] = []
    for entry in entries:
        best: tuple[str, int] | None = None
        for word in _entry_words(entry):
            idx = text.find(word)
            if idx < 0:
                continue
            if best is None or len(word) > len(best[0]):
                best = (word, idx)
        if best is not None:
            candidates.append((entry, best[0], best[1]))
    candidates.sort(key=lambda item: (-len(item[1]), -(item[0].sort or 0), item[0].id))
    covered = [False] * len(text)
    chosen: list[tuple[DreamEntry, str, int]] = []
    for entry, word, idx in candidates:
        if any(covered[idx : idx + len(word)]):
            continue
        for pos in range(idx, idx + len(word)):
            covered[pos] = True
        chosen.append((entry, word, idx))
        if len(chosen) >= MAX_DREAM_MATCH:
            break
    chosen.sort(key=lambda item: item[2])
    return chosen


def _luck_summary(matched: list[DreamEntry]) -> tuple[dict[str, int], str]:
    counts = {"吉": 0, "平": 0, "凶": 0}
    for entry in matched:
        key = entry.luck if entry.luck in counts else "平"
        counts[key] += 1
    if not matched:
        return counts, "待细品"
    good, bad = counts["吉"], counts["凶"]
    if bad > good:
        return counts, "需多留意"
    if good > bad and bad == 0:
        return counts, "偏积极"
    if good > bad:
        return counts, "整体偏吉，略有提醒"
    return counts, "平稳中带变化"


async def analyze_dream(session: AsyncSession, user: User, payload: DreamAnalyzeRequest) -> dict[str, Any]:
    text = (payload.dream or "").strip()
    if len(text) < 2:
        raise AppError(40003, "请描述一下你的梦境")
    entries = list(
        (
            await session.execute(
                select(DreamEntry).where(DreamEntry.status == 1).order_by(DreamEntry.sort.desc(), DreamEntry.id.asc())
            )
        )
        .scalars()
        .all()
    )
    chosen = match_dream_entries(text, entries)
    matched_items = [entry for entry, _, _ in chosen]
    matched = [dream_dict(entry) for entry in matched_items]
    luck_counts, luck_level = _luck_summary(matched_items)
    symbols = [entry.keyword for entry in matched_items]
    if symbols:
        summary = (
            f"梦境中出现「{'、'.join(symbols)}」等意象，整体倾向：{luck_level}。"
            "传统解梦与心理视角可以结合参考，梦境更多反映近期情绪、压力与记忆的整理。"
        )
        title = "周公解梦 · " + "、".join(symbols[:3])
    else:
        summary = "没有匹配到常见梦象词条，可以从近期压力、情绪与睡眠状态去理解这段梦境。"
        title = "周公解梦 · 梦境解析"
    result: dict[str, Any] = {
        "kind": "dream",
        "dreamText": text,
        "matched": matched,
        "symbols": symbols,
        "luckCounts": luck_counts,
        "luckLevel": luck_level,
        "summary": summary,
        "disclaimer": DISCLAIMER,
    }
    record = await _create_record(session, user.id, "dream", title, None, {"dreamText": text}, result)
    result["recordId"] = str(record.id)
    return result


async def dream_hot(session: AsyncSession) -> list[dict[str, Any]]:
    rows = list(
        (
            await session.execute(
                select(DreamEntry)
                .where(DreamEntry.status == 1)
                .order_by(DreamEntry.sort.desc(), DreamEntry.id.asc())
                .limit(HOT_DREAM_LIMIT)
            )
        )
        .scalars()
        .all()
    )
    return [{"keyword": item.keyword, "luck": item.luck, "category": item.category} for item in rows]


async def admin_list_fortune_signs(session: AsyncSession) -> list[dict[str, Any]]:
    rows = list((await session.execute(select(FortuneSign).order_by(FortuneSign.sign_no.asc()))).scalars().all())
    return [sign_dict(item, admin=True) for item in rows]


async def admin_update_fortune_sign(
    session: AsyncSession, sign_no: int, payload: FortuneSignUpdateRequest
) -> dict[str, Any]:
    item = await session.get(FortuneSign, sign_no)
    if item is None:
        raise AppError(40401, "签文不存在")
    item.title = payload.title.strip()
    item.level = payload.level.strip()
    item.story = (payload.story or "").strip() or None
    item.poem = payload.poem.strip()
    item.meaning = payload.meaning.strip()
    item.advice = (payload.advice or "").strip() or None
    item.keywords = (payload.keywords or "").strip() or None
    await session.commit()
    await session.refresh(item)
    return sign_dict(item, admin=True)


async def admin_list_dream_entries(session: AsyncSession) -> list[dict[str, Any]]:
    rows = list(
        (await session.execute(select(DreamEntry).order_by(DreamEntry.sort.desc(), DreamEntry.id.asc())))
        .scalars()
        .all()
    )
    return [dream_dict(item, admin=True) for item in rows]


async def admin_save_dream_entry(
    session: AsyncSession, entry_id: int | None, payload: DreamEntrySaveRequest
) -> dict[str, Any]:
    keyword = payload.keyword.strip()
    existing = (await session.execute(select(DreamEntry).where(DreamEntry.keyword == keyword))).scalar_one_or_none()
    if entry_id is None:
        if existing is not None:
            raise AppError(40003, "该梦象关键词已存在")
        item = DreamEntry(id=next_id(), keyword=keyword)
        session.add(item)
    else:
        item = await session.get(DreamEntry, entry_id)
        if item is None:
            raise AppError(40401, "梦象词条不存在")
        if existing is not None and existing.id != item.id:
            raise AppError(40003, "该梦象关键词已存在")
        item.keyword = keyword
    item.aliases = (payload.aliases or "").strip() or None
    item.category = payload.category.strip() or "其他"
    item.luck = payload.luck
    item.title = payload.title.strip()
    item.traditional = payload.traditional.strip()
    item.psychology = payload.psychology.strip()
    item.advice = (payload.advice or "").strip() or None
    item.sort = payload.sort
    item.status = 1 if payload.status else 0
    await session.commit()
    await session.refresh(item)
    return dream_dict(item, admin=True)


async def admin_delete_dream_entry(session: AsyncSession, entry_id: int) -> None:
    item = await session.get(DreamEntry, entry_id)
    if item is None:
        raise AppError(40401, "梦象词条不存在")
    await session.delete(item)
    await session.commit()
