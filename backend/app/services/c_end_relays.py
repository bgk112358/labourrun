import asyncio
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models import RelayEntry, RelayProject, User
from app.services.relays import (
    ENTRY_CONFIRMED,
    ENTRY_STATUS_TEXT,
    ENTRY_WAITLISTED,
    entry_counts,
    load_entries,
    normalize_phone,
    normalize_remark,
    project_base_dict,
    promote_waitlist,
)
from app.utils.snowflake import next_id

SUBMIT_TIMEOUT_SECONDS = 30
TIMEOUT_ERROR_CODE = 42013
CLOSED_ERROR_CODE = 42014
DUPLICATE_ERROR_CODE = 42015

# 单进程内按接龙项目串行处理写操作：asyncio.Lock 按等待顺序 FIFO 唤醒，
# 保证提交顺序与 30 秒排队超时；同时事务内对项目行加 FOR UPDATE 兜底。
_project_locks: dict[int, asyncio.Lock] = {}


def _lock_for(project_id: int) -> asyncio.Lock:
    lock = _project_locks.get(project_id)
    if lock is None:
        lock = asyncio.Lock()
        _project_locks[project_id] = lock
    return lock


async def _acquire_project_lock(project_id: int) -> asyncio.Lock:
    lock = _lock_for(project_id)
    try:
        await asyncio.wait_for(
            lock.acquire(), timeout=SUBMIT_TIMEOUT_SECONDS
        )
    except TimeoutError:
        raise AppError(TIMEOUT_ERROR_CODE, "提交超时，请稍后重试") from None
    return lock


def _public_project_dict(
    project: RelayProject, confirmed_count: int, waitlist_count: int
) -> dict[str, Any]:
    data = project_base_dict(project, confirmed_count, waitlist_count)
    data.pop("visible", None)
    data.pop("sort", None)
    return data


def _detail_dict(
    project: RelayProject,
    entries: list[dict[str, Any]],
    result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    confirmed = sum(1 for item in entries if item["status"] == ENTRY_CONFIRMED)
    waitlist = len(entries) - confirmed
    data = _public_project_dict(project, confirmed, waitlist)
    data["entries"] = entries
    if result is not None:
        data["result"] = result
    return data


async def list_public_relays(
    session: AsyncSession,
    *,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    filters = [RelayProject.visible == 1]
    total = await session.scalar(
        select(func.count()).select_from(RelayProject).where(*filters)
    )
    result = await session.execute(
        select(RelayProject)
        .where(*filters)
        .order_by(
            RelayProject.sort.desc(),
            RelayProject.created_at.desc(),
            RelayProject.id.desc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    projects = list(result.scalars().all())
    counts: dict[int, dict[str, int]] = {}
    if projects:
        rows = await session.execute(
            select(RelayEntry.project_id, RelayEntry.status, func.count())
            .where(RelayEntry.project_id.in_([item.id for item in projects]))
            .group_by(RelayEntry.project_id, RelayEntry.status)
        )
        for project_id, entry_status, count in rows.all():
            bucket = counts.setdefault(int(project_id), {})
            bucket[entry_status] = int(count)
    return {
        "list": [
            _public_project_dict(
                item,
                counts.get(item.id, {}).get(ENTRY_CONFIRMED, 0),
                counts.get(item.id, {}).get(ENTRY_WAITLISTED, 0),
            )
            for item in projects
        ],
        "page": page,
        "pageSize": page_size,
        "total": int(total or 0),
    }


async def _load_visible_project(
    session: AsyncSession, project_id: int, *, lock: bool = False
) -> RelayProject:
    stmt = (
        select(RelayProject)
        .where(RelayProject.id == project_id, RelayProject.visible == 1)
        .execution_options(populate_existing=True)
    )
    if lock:
        stmt = stmt.with_for_update()
    project = (await session.execute(stmt)).scalar_one_or_none()
    if project is None:
        raise AppError(40401, "接龙不存在或已下架")
    return project


async def get_public_relay(
    session: AsyncSession, project_id: int, user: User | None
) -> dict[str, Any]:
    project = await _load_visible_project(session, project_id)
    entries = await load_entries(
        session, project_id, user.id if user is not None else None
    )
    return _detail_dict(project, entries)


async def _load_valid_user(session: AsyncSession, user_id: int) -> User:
    user = (
        await session.execute(
            select(User)
            .where(User.id == user_id)
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()
    if user is None:
        raise AppError(40001, "登录凭证无效", http_status=401)
    if user.status != 1:
        raise AppError(40006, "账号已被禁用", http_status=403)
    return user


def _ensure_open(project: RelayProject) -> None:
    if project.status != "open":
        raise AppError(CLOSED_ERROR_CODE, "接龙已结束")


async def create_relay_entry(
    session: AsyncSession,
    project_id: int,
    user_id: int,
    remark: str,
    phone: str | None = None,
) -> dict[str, Any]:
    text = normalize_remark(remark)
    lock = await _acquire_project_lock(project_id)
    try:
        try:
            user = await _load_valid_user(session, user_id)
            project = await _load_visible_project(session, project_id, lock=True)
            _ensure_open(project)
            phone_value = normalize_phone(phone, bool(project.phone_required))
            existing = await session.scalar(
                select(RelayEntry.id)
                .where(
                    RelayEntry.project_id == project_id,
                    RelayEntry.user_id == user.id,
                )
                .limit(1)
            )
            if existing is not None:
                raise AppError(DUPLICATE_ERROR_CODE, "已接龙，无需重复提交")
            promoted = await promote_waitlist(session, project)
            counts = await entry_counts(session, project_id)
            capacity = int(project.capacity or 0)
            if capacity > 0 and counts[ENTRY_CONFIRMED] >= capacity:
                entry_status = ENTRY_WAITLISTED
            else:
                entry_status = ENTRY_CONFIRMED
            project.last_seq = int(project.last_seq or 0) + 1
            entry = RelayEntry(
                id=next_id(),
                project_id=project_id,
                user_id=user.id,
                seq=project.last_seq,
                status=entry_status,
                remark=text,
                phone=phone_value,
            )
            session.add(entry)
            entry_id = entry.id
            await session.commit()
            # 更新了 relay_project.last_seq，commit 后 updated_at 等列会被标记过期，
            # 异步会话里直接访问会触发隐式 IO 报错，这里显式刷新一次
            await session.refresh(project)
        except IntegrityError:
            await session.rollback()
            raise AppError(DUPLICATE_ERROR_CODE, "已接龙，无需重复提交") from None
        except Exception:
            await session.rollback()
            raise
        entries = await load_entries(session, project_id, user.id)
        result = {
            "entryId": str(entry_id),
            "status": entry_status,
            "statusText": ENTRY_STATUS_TEXT[entry_status],
            "promotedCount": len(promoted),
        }
        return _detail_dict(project, entries, result)
    finally:
        lock.release()


async def _load_owned_entry(
    session: AsyncSession,
    project_id: int,
    entry_id: int,
    user_id: int,
    not_found_message: str,
) -> RelayEntry:
    entry = (
        await session.execute(
            select(RelayEntry)
            .where(
                RelayEntry.id == entry_id,
                RelayEntry.project_id == project_id,
                RelayEntry.user_id == user_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if entry is None:
        raise AppError(40401, not_found_message)
    return entry


async def update_relay_entry(
    session: AsyncSession,
    project_id: int,
    entry_id: int,
    user_id: int,
    remark: str,
    phone: str | None = None,
) -> dict[str, Any]:
    text = normalize_remark(remark)
    lock = await _acquire_project_lock(project_id)
    try:
        try:
            user = await _load_valid_user(session, user_id)
            project = await _load_visible_project(session, project_id, lock=True)
            _ensure_open(project)
            phone_required = bool(project.phone_required)
            phone_value = normalize_phone(phone, True) if phone_required else None
            entry = await _load_owned_entry(
                session,
                project_id,
                entry_id,
                user.id,
                "接龙记录不存在或无权修改",
            )
            entry.remark = text
            if phone_required:
                entry.phone = phone_value
            entry_status = entry.status
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        entries = await load_entries(session, project_id, user.id)
        result = {
            "entryId": str(entry_id),
            "status": entry_status,
            "statusText": ENTRY_STATUS_TEXT.get(entry_status, "接龙"),
            "promotedCount": 0,
        }
        return _detail_dict(project, entries, result)
    finally:
        lock.release()


async def cancel_relay_entry(
    session: AsyncSession, project_id: int, entry_id: int, user_id: int
) -> dict[str, Any]:
    lock = await _acquire_project_lock(project_id)
    try:
        try:
            user = await _load_valid_user(session, user_id)
            project = await _load_visible_project(session, project_id, lock=True)
            _ensure_open(project)
            entry = await _load_owned_entry(
                session,
                project_id,
                entry_id,
                user.id,
                "接龙记录不存在或无权取消",
            )
            deleted_status = entry.status
            await session.delete(entry)
            await session.flush()
            promoted: list[RelayEntry] = []
            if deleted_status == ENTRY_CONFIRMED:
                promoted = await promote_waitlist(session, project)
            await session.commit()
            promoted_ids = [str(item.id) for item in promoted]
        except Exception:
            await session.rollback()
            raise
        entries = await load_entries(session, project_id, user.id)
        result = {
            "entryId": str(entry_id),
            "status": deleted_status,
            "statusText": ENTRY_STATUS_TEXT.get(deleted_status, "接龙"),
            "deleted": True,
            "promotedCount": len(promoted_ids),
            "promotedEntryIds": promoted_ids,
        }
        return _detail_dict(project, entries, result)
    finally:
        lock.release()
