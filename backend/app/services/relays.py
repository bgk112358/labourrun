import re
from datetime import datetime
from typing import Any

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models import AdminUser, RelayEntry, RelayProject, User
from app.schemas.relay import RelayCreateRequest, RelayUpdateRequest
from app.utils.snowflake import next_id

RELAY_STATUSES = {"open", "closed"}
REMARK_MAX_LENGTH = 200
ENTRY_CONFIRMED = "confirmed"
ENTRY_WAITLISTED = "waitlisted"
ENTRY_STATUS_TEXT = {
    ENTRY_CONFIRMED: "接龙",
    ENTRY_WAITLISTED: "候补接龙",
}
PHONE_RE = re.compile(r"^1[3-9]\d{9}$")


def dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def parse_relay_id(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, "接龙不存在") from exc


def parse_entry_id(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, "接龙记录不存在") from exc


def normalize_remark(value: str | None) -> str:
    remark = (value or "").strip()
    if not remark:
        raise AppError(40003, "请填写名字")
    if len(remark) > REMARK_MAX_LENGTH:
        raise AppError(40003, f"名字不能超过 {REMARK_MAX_LENGTH} 字")
    return remark


def normalize_phone(value: str | None, required: bool) -> str | None:
    phone = (value or "").strip()
    if not required:
        return None
    if not phone:
        raise AppError(40003, "请填写手机号")
    if not PHONE_RE.fullmatch(phone):
        raise AppError(40003, "手机号格式不正确")
    return phone


def normalize_project_payload(
    payload: RelayCreateRequest | RelayUpdateRequest,
) -> dict[str, Any]:
    title = payload.title.strip()
    if not title:
        raise AppError(40003, "请输入接龙主题")
    description = payload.description.strip() if payload.description else ""
    remark_example = payload.remarkExample.strip() if payload.remarkExample else ""
    if len(description) > 2000:
        raise AppError(40003, "接龙说明不能超过 2000 字")
    if len(remark_example) > REMARK_MAX_LENGTH:
        raise AppError(40003, f"报名模板示例不能超过 {REMARK_MAX_LENGTH} 字")
    activity_time = payload.activityTime.strip() if payload.activityTime else ""
    if activity_time:
        try:
            datetime.strptime(activity_time, "%Y-%m-%d %H:%M")
        except ValueError as exc:
            raise AppError(40003, "活动签到时间格式不正确，请选择活动签到时间") from exc
    return {
        "title": title,
        "description": description or None,
        "remark_example": remark_example or None,
        "visible": int(payload.visible),
        "status": payload.status,
        "capacity": int(payload.capacity or 0),
        "phone_required": int(payload.phoneRequired),
        "activity_time": activity_time or None,
        "sort": payload.sort,
    }


def project_base_dict(
    project: RelayProject, confirmed_count: int, waitlist_count: int
) -> dict[str, Any]:
    capacity = int(project.capacity or 0)
    return {
        "id": str(project.id),
        "title": project.title,
        "description": project.description,
        "remarkExample": project.remark_example,
        "visible": bool(project.visible),
        "status": project.status,
        "isOpen": project.status == "open",
        "capacity": capacity,
        "phoneRequired": bool(project.phone_required),
        "activityTime": project.activity_time,
        "confirmedCount": confirmed_count,
        "waitlistCount": waitlist_count,
        "entryCount": confirmed_count + waitlist_count,
        "isFull": capacity > 0 and confirmed_count >= capacity,
        "sort": project.sort,
        "createdAt": dt(project.created_at),
        "updatedAt": dt(project.updated_at),
    }


async def load_entries(
    session: AsyncSession,
    project_id: int,
    current_user_id: int | None = None,
    include_phone: bool = False,
) -> list[dict[str, Any]]:
    rows = await session.execute(
        select(RelayEntry, User.nickname, User.avatar_url)
        .outerjoin(User, User.id == RelayEntry.user_id)
        .where(RelayEntry.project_id == project_id)
        .order_by(RelayEntry.seq.asc(), RelayEntry.id.asc())
    )
    items: list[dict[str, Any]] = []
    confirmed_index = 0
    waitlist_index = 0
    for entry, nickname, avatar_url in rows.all():
        if entry.status == ENTRY_WAITLISTED:
            waitlist_index += 1
            order = waitlist_index
            order_text = f"候{order}"
        else:
            confirmed_index += 1
            order = confirmed_index
            order_text = str(order)
        is_mine = current_user_id is not None and entry.user_id == current_user_id
        item = {
            "id": str(entry.id),
            "order": order,
            "orderText": order_text,
            "seq": entry.seq,
            "status": entry.status,
            "statusText": ENTRY_STATUS_TEXT.get(entry.status, "接龙"),
            "userId": str(entry.user_id) if entry.user_id is not None else None,
            "nickname": nickname or "微信用户",
            "avatarUrl": avatar_url,
            "remark": entry.remark,
            "isMine": is_mine,
            "createdAt": dt(entry.created_at),
            "updatedAt": dt(entry.updated_at),
        }
        # 手机号仅后台可见；本人编辑自己的记录时返回，用于预填编辑框
        if include_phone or is_mine:
            item["phone"] = entry.phone
        items.append(item)
    return items


async def entry_counts(session: AsyncSession, project_id: int) -> dict[str, int]:
    rows = await session.execute(
        select(RelayEntry.status, func.count())
        .where(RelayEntry.project_id == project_id)
        .group_by(RelayEntry.status)
    )
    counts = {ENTRY_CONFIRMED: 0, ENTRY_WAITLISTED: 0}
    for status, count in rows.all():
        if status in counts:
            counts[status] = int(count)
    return counts


async def promote_waitlist(
    session: AsyncSession, project: RelayProject
) -> list[RelayEntry]:
    """在已锁定接龙项目行的事务内，按候补顺序把候补转为接龙。"""
    capacity = int(project.capacity or 0)
    counts = await entry_counts(session, project.id)
    confirmed = counts[ENTRY_CONFIRMED]
    promoted: list[RelayEntry] = []
    while capacity == 0 or confirmed < capacity:
        wait_entry = (
            await session.execute(
                select(RelayEntry)
                .where(
                    RelayEntry.project_id == project.id,
                    RelayEntry.status == ENTRY_WAITLISTED,
                )
                .order_by(RelayEntry.seq.asc(), RelayEntry.id.asc())
                .limit(1)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if wait_entry is None:
            break
        wait_entry.status = ENTRY_CONFIRMED
        promoted.append(wait_entry)
        confirmed += 1
        await session.flush()
    return promoted


async def load_project(
    session: AsyncSession,
    project_id: int,
    *,
    lock: bool = False,
    not_found_message: str = "接龙不存在",
) -> RelayProject:
    stmt = (
        select(RelayProject)
        .where(RelayProject.id == project_id)
        .execution_options(populate_existing=True)
    )
    if lock:
        stmt = stmt.with_for_update()
    project = (await session.execute(stmt)).scalar_one_or_none()
    if project is None:
        raise AppError(40401, not_found_message)
    return project


async def list_relays(
    session: AsyncSession,
    *,
    page: int,
    page_size: int,
    keyword: str | None = None,
    visible: str | None = None,
    status: str | None = None,
) -> dict[str, Any]:
    filters = []
    if keyword and keyword.strip():
        token = f"%{keyword.strip()}%"
        filters.append(
            or_(
                RelayProject.title.like(token),
                RelayProject.description.like(token),
                RelayProject.remark_example.like(token),
            )
        )
    if visible is not None and visible != "":
        if visible not in {"0", "1"}:
            raise AppError(40003, "可见状态参数不合法")
        filters.append(RelayProject.visible == int(visible))
    if status and status != "all":
        if status not in RELAY_STATUSES:
            raise AppError(40003, "接龙状态参数不合法")
        filters.append(RelayProject.status == status)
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
            project_base_dict(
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


async def create_relay(
    session: AsyncSession, admin: AdminUser, payload: RelayCreateRequest
) -> dict[str, Any]:
    data = normalize_project_payload(payload)
    project = RelayProject(
        id=next_id(),
        title=data["title"],
        description=data["description"],
        remark_example=data["remark_example"],
        visible=data["visible"],
        status=data["status"],
        capacity=data["capacity"],
        phone_required=data["phone_required"],
        activity_time=data["activity_time"],
        last_seq=0,
        sort=data["sort"],
        created_by=admin.id,
        updated_by=admin.id,
    )
    session.add(project)
    await session.commit()
    await session.refresh(project)
    return project_base_dict(project, 0, 0)


async def get_relay_detail(
    session: AsyncSession, project_id: int, current_user_id: int | None = None
) -> dict[str, Any]:
    project = await load_project(session, project_id)
    entries = await load_entries(
        session, project_id, current_user_id, include_phone=True
    )
    confirmed = sum(1 for item in entries if item["status"] == ENTRY_CONFIRMED)
    waitlist = len(entries) - confirmed
    data = project_base_dict(project, confirmed, waitlist)
    data["entries"] = entries
    return data


async def update_relay(
    session: AsyncSession,
    admin: AdminUser,
    project_id: int,
    payload: RelayUpdateRequest,
) -> dict[str, Any]:
    data = normalize_project_payload(payload)
    try:
        project = await load_project(session, project_id, lock=True)
        project.title = data["title"]
        project.description = data["description"]
        project.remark_example = data["remark_example"]
        project.visible = data["visible"]
        project.status = data["status"]
        project.capacity = data["capacity"]
        project.phone_required = data["phone_required"]
        project.activity_time = data["activity_time"]
        project.sort = data["sort"]
        project.updated_by = admin.id
        await session.flush()
        # 人数上限调大或改为不限时，按候补顺序自动补位
        await promote_waitlist(session, project)
        await session.commit()
        await session.refresh(project)
    except Exception:
        await session.rollback()
        raise
    counts = await entry_counts(session, project_id)
    return project_base_dict(
        project,
        counts[ENTRY_CONFIRMED],
        counts[ENTRY_WAITLISTED],
    )


async def delete_relay(session: AsyncSession, project_id: int) -> None:
    try:
        await load_project(session, project_id, lock=True)
        await session.execute(
            delete(RelayEntry).where(RelayEntry.project_id == project_id)
        )
        await session.execute(
            delete(RelayProject).where(RelayProject.id == project_id)
        )
        await session.commit()
    except Exception:
        await session.rollback()
        raise


async def delete_relay_entry(
    session: AsyncSession, project_id: int, entry_id: int
) -> dict[str, Any]:
    try:
        project = await load_project(session, project_id, lock=True)
        entry = (
            await session.execute(
                select(RelayEntry)
                .where(
                    RelayEntry.id == entry_id,
                    RelayEntry.project_id == project_id,
                )
                .with_for_update()
            )
        ).scalar_one_or_none()
        if entry is None:
            raise AppError(40401, "接龙记录不存在")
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
    detail = await get_relay_detail(session, project_id)
    detail["result"] = {
        "entryId": str(entry_id),
        "status": deleted_status,
        "promotedCount": len(promoted_ids),
        "promotedEntryIds": promoted_ids,
    }
    return detail
