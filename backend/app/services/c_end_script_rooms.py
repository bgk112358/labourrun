import json
import random
import secrets
import time
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models import (
    OperationLog,
    Script,
    ScriptRoom,
    ScriptRoomPlayer,
    ScriptRoomSearch,
    ScriptRoomTask,
    ScriptRoomVote,
    User,
)
from app.services.script_settings import is_public_room_enabled
from app.services.scripts import get_script_detail
from app.utils.snowflake import next_id

ROOM_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
ROOM_CODE_LENGTH = 6
WAITING_EXPIRE_HOURS = 24
PLAYING_EXPIRE_DAYS = 7
JOIN_LIMIT_PER_MINUTE = 10
PUBLIC_ROOM_MAX_PAGE_SIZE = 20
PUBLIC_ROOM_MAX_RESULTS = 100
_JOIN_ATTEMPTS: dict[int, list[float]] = {}


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def room_time_fields(room: ScriptRoom, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now()
    created_at = _dt(room.created_at)
    if room.status == "waiting" and room.created_at:
        expires_at = room.created_at + timedelta(hours=WAITING_EXPIRE_HOURS)
        remaining = max(0, int((expires_at - now).total_seconds()))
        return {
            "createdAt": created_at,
            "expiresAt": _dt(expires_at),
            "remainingSeconds": remaining,
        }
    return {
        "createdAt": created_at,
        "expiresAt": None,
        "remainingSeconds": 0,
    }


def _parse_payload_id(value: Any, message: str) -> int:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError) as exc:
        raise AppError(40003, message) from exc


def _normalize_room_code(code: str) -> str:
    text = (code or "").strip().upper()
    if not text:
        raise AppError(40003, "请输入房间码")
    if len(text) > 20:
        raise AppError(40003, "房间码格式不正确")
    return text


def _check_join_rate(user_id: int) -> None:
    now = time.monotonic()
    attempts = [item for item in _JOIN_ATTEMPTS.get(user_id, []) if now - item < 60]
    if len(attempts) >= JOIN_LIMIT_PER_MINUTE:
        raise AppError(40004, "加入房间过于频繁，请稍后再试")
    attempts.append(now)
    _JOIN_ATTEMPTS[user_id] = attempts


def _snapshot(room: ScriptRoom) -> dict[str, Any]:
    try:
        data = json.loads(room.script_snapshot)
    except (TypeError, ValueError) as exc:
        raise AppError(50000, "房间剧本快照异常") from exc
    if not isinstance(data, dict):
        raise AppError(50000, "房间剧本快照异常")
    return data


def _snapshot_roles(snapshot: dict[str, Any]) -> list[dict[str, Any]]:
    items = [item for item in (snapshot.get("roles") or []) if isinstance(item, dict)]
    items.sort(key=lambda item: (int(item.get("sortOrder") or 0), str(item.get("id"))))
    return items


def _snapshot_acts(snapshot: dict[str, Any]) -> list[dict[str, Any]]:
    items = [item for item in (snapshot.get("acts") or []) if isinstance(item, dict)]
    items.sort(key=lambda item: int(item.get("actNo") or 0))
    return items


def _snapshot_from_detail(detail: dict[str, Any]) -> dict[str, Any]:
    roles = []
    for role in sorted(
        detail.get("roles") or [],
        key=lambda item: (int(item.get("sortOrder") or 0), str(item.get("id"))),
    ):
        roles.append(
            {
                "id": str(role.get("id")),
                "name": role.get("name") or "",
                "emoji": role.get("emoji"),
                "avatarUrl": role.get("avatarUrl"),
                "publicProfile": role.get("publicProfile") or "",
                "isAnswer": bool(role.get("isAnswer")),
                "sortOrder": int(role.get("sortOrder") or 0),
            }
        )

    acts = []
    for act in sorted(detail.get("acts") or [], key=lambda item: int(item.get("actNo") or 0)):
        act_no = int(act.get("actNo") or 0)
        character_contents: dict[str, str] = {}
        for role in detail.get("roles") or []:
            for item in role.get("actContents") or []:
                if int(item.get("actNo") or 0) != act_no:
                    continue
                content = item.get("content") or ""
                if content.strip():
                    character_contents[str(role.get("id"))] = content
        clues = []
        for clue in detail.get("clues") or []:
            if int(clue.get("actNo") or 0) != act_no:
                continue
            clues.append(
                {
                    "id": str(clue.get("id")),
                    "clueType": clue.get("clueType"),
                    "characterId": str(clue.get("characterId"))
                    if clue.get("characterId") is not None
                    else None,
                    "title": clue.get("title") or "",
                    "content": clue.get("content") or "",
                    "imageUrls": list(clue.get("imageUrls") or []),
                    "searchTarget": clue.get("searchTarget"),
                    "searchLimit": int(clue.get("searchLimit") or 1),
                    "sortOrder": int(clue.get("sortOrder") or 0),
                }
            )
        clues.sort(key=lambda item: (item["sortOrder"], item["id"]))
        tasks = []
        for task in detail.get("tasks") or []:
            if int(task.get("actNo") or 0) != act_no:
                continue
            tasks.append(
                {
                    "id": str(task.get("id")),
                    "characterId": str(task.get("characterId")),
                    "title": task.get("title") or "",
                    "description": task.get("description") or "",
                    "sortOrder": int(task.get("sortOrder") or 0),
                }
            )
        tasks.sort(key=lambda item: (item["sortOrder"], item["id"]))
        votes = []
        for vote in detail.get("votes") or []:
            if int(vote.get("actNo") or 0) != act_no:
                continue
            votes.append(
                {
                    "id": str(vote.get("id")),
                    "title": vote.get("title") or "",
                    "description": vote.get("description") or "",
                    "allowAbstain": bool(vote.get("allowAbstain")),
                    "isCulpritVote": bool(vote.get("isCulpritVote")),
                    "sortOrder": int(vote.get("sortOrder") or 0),
                }
            )
        votes.sort(key=lambda item: (item["sortOrder"], item["id"]))
        acts.append(
            {
                "actNo": act_no,
                "title": act.get("title") or "",
                "publicContent": act.get("publicContent") or "",
                "hostTips": act.get("hostTips"),
                "characterContents": character_contents,
                "clues": clues,
                "tasks": tasks,
                "votes": votes,
            }
        )

    endings = {
        item.get("endingType"): {
            "title": item.get("title") or "",
            "content": item.get("content") or "",
        }
        for item in (detail.get("endings") or [])
    }
    return {
        "scriptId": str(detail.get("id")),
        "title": detail.get("title") or "",
        "coverUrl": detail.get("coverUrl"),
        "hostGuide": detail.get("hostGuide"),
        "searchPointsPerAct": int(detail.get("searchPointsPerAct") or 1),
        "roles": roles,
        "acts": acts,
        "correctEnding": endings.get("correct") or {"title": "", "content": ""},
        "wrongEnding": endings.get("wrong") or {"title": "", "content": ""},
        "truthContent": detail.get("truthContent") or "",
    }


def _apply_expire(room: ScriptRoom, now: datetime) -> bool:
    if room.status == "waiting" and room.created_at and now - room.created_at > timedelta(
        hours=WAITING_EXPIRE_HOURS
    ):
        room.status = "dissolved"
        room.finished_at = now
        room.last_active_at = now
        room.version += 1
        return True
    if room.status == "playing" and room.last_active_at and now - room.last_active_at > timedelta(
        days=PLAYING_EXPIRE_DAYS
    ):
        room.status = "dissolved"
        room.finished_at = now
        room.last_active_at = now
        room.version += 1
        return True
    return False


async def _expire_room(session: AsyncSession, room: ScriptRoom) -> None:
    if _apply_expire(room, datetime.now()):
        await session.commit()


async def expire_overdue_rooms(
    session: AsyncSession, now: datetime | None = None
) -> int:
    now = now or datetime.now()
    waiting_cutoff = now - timedelta(hours=WAITING_EXPIRE_HOURS)
    playing_cutoff = now - timedelta(days=PLAYING_EXPIRE_DAYS)
    stmt = (
        select(ScriptRoom)
        .where(
            or_(
                and_(
                    ScriptRoom.status == "waiting",
                    ScriptRoom.created_at < waiting_cutoff,
                ),
                and_(
                    ScriptRoom.status == "playing",
                    ScriptRoom.last_active_at < playing_cutoff,
                ),
            )
        )
        .with_for_update()
    )
    rows = list((await session.execute(stmt)).scalars().all())
    changed_rooms = []
    for room in rows:
        if _apply_expire(room, now):
            changed_rooms.append(room)
    if changed_rooms:
        await session.commit()
        for room in changed_rooms:
            await session.refresh(room)
    return len(changed_rooms)


async def _room_or_404(
    session: AsyncSession, room_id: int, lock: bool = False
) -> ScriptRoom:
    stmt = select(ScriptRoom).where(ScriptRoom.id == room_id)
    if lock:
        stmt = stmt.with_for_update()
    room = (await session.execute(stmt)).scalar_one_or_none()
    if room is None:
        raise AppError(40401, "房间不存在")
    return room


async def _room_by_code(
    session: AsyncSession, code: str, lock: bool = False
) -> ScriptRoom:
    normalized = _normalize_room_code(code)
    stmt = select(ScriptRoom).where(ScriptRoom.room_code == normalized)
    if lock:
        stmt = stmt.with_for_update()
    room = (await session.execute(stmt)).scalar_one_or_none()
    if room is None:
        raise AppError(40401, "房间不存在，请检查房间码")
    return room


async def _member_row(
    session: AsyncSession, room_id: int, user_id: int, lock: bool = False
) -> ScriptRoomPlayer | None:
    stmt = select(ScriptRoomPlayer).where(
        ScriptRoomPlayer.room_id == room_id,
        ScriptRoomPlayer.user_id == user_id,
    )
    if lock:
        stmt = stmt.with_for_update()
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def _require_active_member(
    session: AsyncSession, room_id: int, user_id: int, lock: bool = False
) -> ScriptRoomPlayer:
    member = await _member_row(session, room_id, user_id, lock=lock)
    if member is not None and member.status == "removed":
        raise AppError(40302, "你已被移出房间", http_status=403)
    if member is None or member.status != "active":
        raise AppError(40302, "无权访问该房间", http_status=403)
    return member


def _require_host(room: ScriptRoom, user: User) -> None:
    if room.host_user_id != user.id:
        raise AppError(40301, "仅房主可操作")


async def _active_player_rows(
    session: AsyncSession, room_id: int
) -> list[tuple[ScriptRoomPlayer, str | None, str | None]]:
    result = await session.execute(
        select(ScriptRoomPlayer, User.nickname, User.avatar_url)
        .outerjoin(User, User.id == ScriptRoomPlayer.user_id)
        .where(
            ScriptRoomPlayer.room_id == room_id,
            ScriptRoomPlayer.status == "active",
        )
        .order_by(
            ScriptRoomPlayer.is_host.desc(),
            ScriptRoomPlayer.joined_at.asc(),
            ScriptRoomPlayer.id.asc(),
        )
    )
    return list(result.all())


async def _active_players_locked(
    session: AsyncSession, room_id: int
) -> list[ScriptRoomPlayer]:
    result = await session.execute(
        select(ScriptRoomPlayer)
        .where(
            ScriptRoomPlayer.room_id == room_id,
            ScriptRoomPlayer.status == "active",
        )
        .order_by(ScriptRoomPlayer.joined_at.asc(), ScriptRoomPlayer.id.asc())
        .with_for_update()
    )
    return list(result.scalars().all())


async def _generate_room_code(session: AsyncSession) -> str:
    for _ in range(30):
        code = "".join(
            secrets.choice(ROOM_CODE_ALPHABET) for _ in range(ROOM_CODE_LENGTH)
        )
        exists = await session.scalar(
            select(ScriptRoom.id).where(ScriptRoom.room_code == code).limit(1)
        )
        if exists is None:
            return code
    raise AppError(50000, "房间码生成失败，请稍后重试")


async def _build_state(
    session: AsyncSession,
    room: ScriptRoom,
    user: User,
    snapshot: dict[str, Any],
) -> dict[str, Any]:
    roles = _snapshot_roles(snapshot)
    acts = _snapshot_acts(snapshot)
    total_acts = len(acts)
    act_map = {int(act.get("actNo") or 0): act for act in acts}
    role_map = {str(role.get("id")): role for role in roles}
    status = room.status
    phase = room.phase
    current_no = room.current_act_no if status in {"playing", "finished"} else 0
    current_act = act_map.get(current_no) if current_no else None

    player_rows = await _active_player_rows(session, room.id)
    players_payload = []
    player_by_user: dict[str, dict[str, Any]] = {}
    role_taken: dict[str, str] = {}
    for player, nickname, avatar_url in player_rows:
        char_id = str(player.character_id) if player.character_id is not None else None
        role = role_map.get(char_id) if char_id else None
        item = {
            "userId": str(player.user_id),
            "nickname": nickname or "",
            "avatarUrl": avatar_url,
            "characterId": char_id,
            "characterName": role.get("name") if role else None,
            "isHost": bool(player.is_host),
            "isSelf": player.user_id == user.id,
        }
        players_payload.append(item)
        player_by_user[item["userId"]] = item
        if char_id:
            role_taken[char_id] = item["userId"]

    roles_payload = [
        {
            "id": str(role.get("id")),
            "name": role.get("name") or "",
            "emoji": role.get("emoji"),
            "avatarUrl": role.get("avatarUrl"),
            "publicProfile": role.get("publicProfile") or "",
            "takenBy": role_taken.get(str(role.get("id"))),
        }
        for role in roles
    ]

    is_host = room.host_user_id == user.id
    my_player = player_by_user.get(str(user.id))
    my_char_id = my_player["characterId"] if my_player else None
    total_players = len(players_payload)

    act_payload = None
    my_role_payload = None
    tasks_payload: list[dict[str, Any]] = []
    if current_act is not None:
        act_payload = {
            "actNo": current_no,
            "title": current_act.get("title") or "",
            "publicContent": current_act.get("publicContent") or "",
        }
        if is_host:
            act_payload["hostTips"] = current_act.get("hostTips")
        if my_char_id:
            role = role_map.get(str(my_char_id)) or {}
            contents = current_act.get("characterContents") or {}
            content = contents.get(str(my_char_id), "") or ""
            done_rows = await session.execute(
                select(ScriptRoomTask).where(
                    ScriptRoomTask.room_id == room.id,
                    ScriptRoomTask.user_id == user.id,
                )
            )
            task_done = {str(item.task_id): bool(item.completed) for item in done_rows.scalars().all()}
            for task in current_act.get("tasks") or []:
                if str(task.get("characterId")) != str(my_char_id):
                    continue
                tasks_payload.append(
                    {
                        "taskId": str(task.get("id")),
                        "actNo": current_no,
                        "title": task.get("title") or "",
                        "description": task.get("description") or "",
                        "completed": task_done.get(str(task.get("id")), False),
                    }
                )
            my_role_payload = {
                "characterId": str(my_char_id),
                "name": role.get("name") or "",
                "emoji": role.get("emoji"),
                "avatarUrl": role.get("avatarUrl"),
                "content": content,
                "tasks": tasks_payload,
            }

    search_rows = list(
        (
            await session.execute(
                select(ScriptRoomSearch)
                .where(ScriptRoomSearch.room_id == room.id)
                .order_by(
                    ScriptRoomSearch.act_no.asc(),
                    ScriptRoomSearch.created_at.asc(),
                    ScriptRoomSearch.id.asc(),
                )
            )
        )
        .scalars()
        .all()
    )
    clue_map: dict[str, dict[str, Any]] = {}
    for act in acts:
        act_no = int(act.get("actNo") or 0)
        for clue in act.get("clues") or []:
            item = dict(clue)
            item["_actNo"] = act_no
            clue_map[str(clue.get("id"))] = item

    public_clues = []
    private_clues = []
    if current_no >= 1:
        for act in acts:
            act_no = int(act.get("actNo") or 0)
            if act_no > current_no:
                continue
            for clue in act.get("clues") or []:
                clue_type = clue.get("clueType")
                if clue_type == "public":
                    public_clues.append(
                        {
                            "id": str(clue.get("id")),
                            "actNo": act_no,
                            "title": clue.get("title") or "",
                            "content": clue.get("content") or "",
                            "imageUrls": list(clue.get("imageUrls") or []),
                        }
                    )
                elif (
                    clue_type == "private"
                    and my_char_id
                    and str(clue.get("characterId")) == str(my_char_id)
                ):
                    private_clues.append(
                        {
                            "id": str(clue.get("id")),
                            "actNo": act_no,
                            "title": clue.get("title") or "",
                            "content": clue.get("content") or "",
                            "imageUrls": list(clue.get("imageUrls") or []),
                        }
                    )

    mine = []
    shared = []
    for row in search_rows:
        clue = clue_map.get(str(row.clue_id))
        if clue is None:
            continue
        act_no = int(clue.get("_actNo") or row.act_no)
        if act_no > current_no:
            continue
        base = {
            "searchId": str(row.id),
            "id": str(row.clue_id),
            "actNo": act_no,
            "title": clue.get("title") or "",
            "content": clue.get("content") or "",
            "imageUrls": list(clue.get("imageUrls") or []),
            "searchTarget": row.search_target,
        }
        if row.user_id == user.id:
            mine.append({**base, "isShared": bool(row.is_shared)})
        if row.is_shared:
            founder = player_by_user.get(str(row.user_id))
            shared.append(
                {
                    **base,
                    "isShared": True,
                    "sharedByUserId": str(row.user_id),
                    "sharedByNickname": founder["nickname"] if founder else "",
                }
            )

    search_payload = None
    if current_act is not None:
        target_groups: dict[str, dict[str, Any]] = {}
        target_order: list[str] = []
        for clue in current_act.get("clues") or []:
            if clue.get("clueType") != "searchable":
                continue
            name = str(clue.get("searchTarget") or "").strip()
            if not name:
                continue
            if name not in target_groups:
                target_groups[name] = {
                    "name": name,
                    "searchLimit": int(clue.get("searchLimit") or 1),
                    "clueIds": [],
                }
                target_order.append(name)
            target_groups[name]["clueIds"].append(str(clue.get("id")))
        act_search_rows = [row for row in search_rows if int(row.act_no) == current_no]
        found_clue_ids = {str(row.clue_id) for row in act_search_rows}
        user_used = sum(1 for row in act_search_rows if row.user_id == user.id)
        points_total = int(snapshot.get("searchPointsPerAct") or 1)
        targets = []
        for name in target_order:
            group = target_groups[name]
            limit_count = min(
                int(group["searchLimit"]),
                len(group["clueIds"]),
            )
            found = sum(1 for clue_id in group["clueIds"] if clue_id in found_clue_ids)
            remaining = max(limit_count - found, 0)
            targets.append(
                {
                    "name": name,
                    "searchLimit": limit_count,
                    "foundCount": found,
                    "remaining": remaining,
                    "searched": remaining <= 0,
                }
            )
        search_payload = {
            "pointsTotal": points_total,
            "pointsUsed": user_used,
            "pointsRemaining": max(points_total - user_used, 0),
            "targets": targets,
        }

    vote_rows = list(
        (
            await session.execute(
                select(ScriptRoomVote)
                .where(ScriptRoomVote.room_id == room.id)
                .order_by(ScriptRoomVote.created_at.asc(), ScriptRoomVote.id.asc())
            )
        )
        .scalars()
        .all()
    )
    records_by_vote: dict[str, list[ScriptRoomVote]] = defaultdict(list)
    for row in vote_rows:
        records_by_vote[str(row.vote_id)].append(row)

    votes_payload = []
    if current_act is not None:
        for vote in current_act.get("votes") or []:
            vote_id = str(vote.get("id"))
            records = records_by_vote.get(vote_id, [])
            my_record = next((item for item in records if item.user_id == user.id), None)
            my_target = (
                str(my_record.target_character_id)
                if my_record is not None and my_record.target_character_id is not None
                else None
            )
            votes_payload.append(
                {
                    "voteId": vote_id,
                    "actNo": current_no,
                    "title": vote.get("title") or "",
                    "description": vote.get("description") or "",
                    "allowAbstain": bool(vote.get("allowAbstain")),
                    "myTargetCharacterId": my_target,
                    "mySubmitted": my_record is not None,
                    "myAbstained": my_record is not None and my_record.target_character_id is None,
                    "submittedCount": len(records),
                    "totalPlayers": total_players,
                }
            )

    reveal_payload = None
    ending_payload = None
    if current_act is not None and phase == "reveal":
        vote_results = []
        culprit_counts = None
        for vote in current_act.get("votes") or []:
            vote_id = str(vote.get("id"))
            records = records_by_vote.get(vote_id, [])
            counts_map = {str(role.get("id")): 0 for role in roles}
            abstain_count = 0
            for record in records:
                if record.target_character_id is None:
                    abstain_count += 1
                else:
                    target_id = str(record.target_character_id)
                    if target_id in counts_map:
                        counts_map[target_id] += 1
            counts = [
                {
                    "characterId": str(role.get("id")),
                    "characterName": role.get("name") or "",
                    "votes": counts_map.get(str(role.get("id")), 0),
                }
                for role in roles
            ]
            vote_results.append(
                {
                    "voteId": vote_id,
                    "actNo": current_no,
                    "title": vote.get("title") or "",
                    "description": vote.get("description") or "",
                    "totalPlayers": total_players,
                    "submittedCount": len(records),
                    "abstainCount": abstain_count,
                    "notVotedCount": max(total_players - len(records), 0),
                    "counts": counts,
                }
            )
            if bool(vote.get("isCulpritVote")):
                culprit_counts = counts
        reveal_payload = {"actNo": current_no, "votes": vote_results}

        if status == "finished" and current_no == total_acts:
            result_type = "wrong"
            if culprit_counts:
                positive = [item for item in culprit_counts if item["votes"] > 0]
                if positive:
                    max_votes = max(item["votes"] for item in positive)
                    top = [item for item in positive if item["votes"] == max_votes]
                    answer_ids = [
                        str(role.get("id"))
                        for role in roles
                        if bool(role.get("isAnswer"))
                    ]
                    if (
                        len(top) == 1
                        and len(answer_ids) == 1
                        and top[0]["characterId"] == answer_ids[0]
                    ):
                        result_type = "correct"
            ending_key = "correctEnding" if result_type == "correct" else "wrongEnding"
            ending = snapshot.get(ending_key) or {}
            ending_payload = {
                "resultType": result_type,
                "endingTitle": ending.get("title") if isinstance(ending, dict) else "",
                "endingContent": ending.get("content") if isinstance(ending, dict) else "",
                "truthContent": snapshot.get("truthContent") or "",
            }

    payload: dict[str, Any] = {
        "changed": True,
        "version": room.version,
        "room": {
            "id": str(room.id),
            "roomCode": room.room_code,
            "status": room.status,
            "phase": room.phase,
            "currentActNo": room.current_act_no,
            "totalActs": total_acts,
            "isHost": is_host,
            "isPublic": bool(room.is_public),
            "startedAt": _dt(room.started_at),
            "finishedAt": _dt(room.finished_at),
            **room_time_fields(room),
        },
        "script": {
            "id": str(room.script_id),
            "title": snapshot.get("title") or "",
            "coverUrl": snapshot.get("coverUrl"),
            "roleCount": len(roles),
        },
        "players": players_payload,
        "roles": roles_payload,
        "act": act_payload,
        "myRole": my_role_payload,
        "clues": {
            "public": public_clues,
            "private": private_clues,
            "mine": mine,
            "shared": shared,
        },
        "search": search_payload,
        "votes": votes_payload,
        "reveal": reveal_payload,
        "ending": ending_payload,
    }
    if is_host:
        payload["hostGuide"] = snapshot.get("hostGuide")
    return payload


async def _state_response(
    session: AsyncSession, room: ScriptRoom, user: User
) -> dict[str, Any]:
    return await _build_state(session, room, user, _snapshot(room))


async def create_room(
    session: AsyncSession, user: User, script_id_value: Any
) -> dict[str, Any]:
    script_id = _parse_payload_id(script_id_value, "剧本ID不合法")
    script = await session.get(Script, script_id)
    if script is None or script.status != "published":
        raise AppError(40401, "剧本不存在或已下架")
    if script.game_mode != "multi":
        raise AppError(40003, "该剧本不是多人剧本，无法创建房间")
    detail = await get_script_detail(session, script_id)
    snapshot = _snapshot_from_detail(detail)
    if len(snapshot["roles"]) < 2:
        raise AppError(42301, "剧本角色配置不完整，无法创建房间")

    now = datetime.now()
    room = ScriptRoom(
        id=next_id(),
        room_code=await _generate_room_code(session),
        script_id=script.id,
        script_snapshot=json.dumps(snapshot, ensure_ascii=False),
        host_user_id=user.id,
        status="waiting",
        phase="lobby",
        current_act_no=0,
        version=1,
        is_public=0,
        last_active_at=now,
        created_at=now,
        updated_at=now,
    )
    session.add(room)
    session.add(
        ScriptRoomPlayer(
            id=next_id(),
            room_id=room.id,
            user_id=user.id,
            character_id=None,
            is_host=1,
            status="active",
            joined_at=now,
        )
    )
    await session.commit()
    return await _state_response(session, room, user)


async def preview_room(
    session: AsyncSession, user: User, code: str
) -> dict[str, Any]:
    room = await _room_by_code(session, code)
    await _expire_room(session, room)
    snapshot = _snapshot(room)
    roles = _snapshot_roles(snapshot)
    player_rows = await _active_player_rows(session, room.id)
    host_row = await session.get(User, room.host_user_id)
    member = await _member_row(session, room.id, user.id)
    joined = bool(member is not None and member.status == "active")
    active_count = len(player_rows)
    return {
        "roomId": str(room.id),
        "roomCode": room.room_code,
        "scriptId": str(room.script_id),
        "scriptTitle": snapshot.get("title") or "",
        "coverUrl": snapshot.get("coverUrl"),
        "host": {
            "id": str(room.host_user_id),
            "nickname": host_row.nickname if host_row else "",
        },
        "playerCount": active_count,
        "roleCount": len(roles),
        "status": room.status,
        "phase": room.phase,
        "isPublic": bool(room.is_public),
        **room_time_fields(room),
        "joined": joined,
        "canJoin": (
            room.status == "waiting"
            and not joined
            and active_count < len(roles)
            and not (member is not None and member.status == "removed")
        ),
    }


async def join_room(
    session: AsyncSession, user: User, code: str
) -> dict[str, Any]:
    _check_join_rate(user.id)
    room = await _room_by_code(session, code, lock=True)
    await _expire_room(session, room)
    if room.status == "dissolved":
        raise AppError(42301, "房间已解散")
    if room.status == "finished":
        raise AppError(42301, "游戏已结束，无法加入")
    if room.status != "waiting":
        raise AppError(42301, "游戏已开始，无法加入")

    snapshot = _snapshot(room)
    roles = _snapshot_roles(snapshot)
    member = await _member_row(session, room.id, user.id, lock=True)
    if member is not None and member.status == "active":
        return await _build_state(session, room, user, snapshot)
    if member is not None and member.status == "removed":
        raise AppError(40302, "你已被移出房间")

    active_players = await _active_players_locked(session, room.id)
    if len(active_players) >= len(roles):
        raise AppError(42301, "房间已满")

    now = datetime.now()
    if member is not None:
        member.status = "active"
        member.character_id = None
        member.left_at = None
        member.joined_at = now
    else:
        session.add(
            ScriptRoomPlayer(
                id=next_id(),
                room_id=room.id,
                user_id=user.id,
                character_id=None,
                is_host=0,
                status="active",
                joined_at=now,
            )
        )
    room.version += 1
    room.last_active_at = now
    await session.commit()
    return await _build_state(session, room, user, snapshot)


async def my_rooms(
    session: AsyncSession, user: User, status_filter: str | None
) -> dict[str, Any]:
    if status_filter and status_filter not in {"active", "finished", "all"}:
        raise AppError(40003, "房间筛选参数不合法")
    result = await session.execute(
        select(ScriptRoom, ScriptRoomPlayer)
        .join(ScriptRoomPlayer, ScriptRoomPlayer.room_id == ScriptRoom.id)
        .where(ScriptRoomPlayer.user_id == user.id)
        .order_by(ScriptRoom.updated_at.desc(), ScriptRoom.id.desc())
        .limit(200)
    )
    rows = list(result.all())
    now = datetime.now()
    changed = False
    for room, _ in rows:
        changed = _apply_expire(room, now) or changed
    if changed:
        await session.commit()

    filtered: list[tuple[ScriptRoom, ScriptRoomPlayer]] = []
    for room, player in rows:
        is_active = room.status in {"waiting", "playing"} and player.status == "active"
        is_finished = room.status in {"finished", "dissolved"}
        if status_filter == "active":
            keep = is_active
        elif status_filter == "finished":
            keep = is_finished
        else:
            keep = is_active or is_finished
        if keep:
            filtered.append((room, player))

    room_ids = [room.id for room, _ in filtered]
    counts: dict[int, int] = {}
    if room_ids:
        count_rows = await session.execute(
            select(ScriptRoomPlayer.room_id, func.count())
            .where(
                ScriptRoomPlayer.room_id.in_(room_ids),
                ScriptRoomPlayer.status == "active",
            )
            .group_by(ScriptRoomPlayer.room_id)
        )
        counts = {room_id: int(count) for room_id, count in count_rows.all()}

    items = []
    for room, player in filtered:
        snapshot = _snapshot(room)
        roles = _snapshot_roles(snapshot)
        role_map = {str(role.get("id")): role for role in roles}
        char_id = str(player.character_id) if player.character_id is not None else None
        role = role_map.get(char_id) if char_id else None
        items.append(
            {
                "id": str(room.id),
                "roomCode": room.room_code,
                "scriptId": str(room.script_id),
                "scriptTitle": snapshot.get("title") or "",
                "coverUrl": snapshot.get("coverUrl"),
                "status": room.status,
                "phase": room.phase,
                "currentActNo": room.current_act_no,
                "totalActs": len(_snapshot_acts(snapshot)),
                "playerCount": counts.get(room.id, 0),
                "roleCount": len(roles),
                "isHost": room.host_user_id == user.id,
                "isPublic": bool(room.is_public),
                "myRole": {
                    "characterId": char_id,
                    "name": role.get("name") if role else None,
                    "emoji": role.get("emoji") if role else None,
                }
                if role
                else None,
                "startedAt": _dt(room.started_at),
                "finishedAt": _dt(room.finished_at),
                "lastActiveAt": _dt(room.last_active_at),
                "createdAt": _dt(room.created_at),
                "updatedAt": _dt(room.updated_at),
            }
        )
    return {"list": items}


async def get_room_state(
    session: AsyncSession,
    room_id: int,
    user: User,
    version: int | None = None,
) -> dict[str, Any]:
    room = await _room_or_404(session, room_id)
    await _expire_room(session, room)
    await _require_active_member(session, room.id, user.id)
    if version is not None and version == room.version:
        return {"changed": False, "version": room.version}
    return await _state_response(session, room, user)


async def list_public_rooms(
    session: AsyncSession,
    user: User | None,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    if page < 1 or page_size < 1:
        raise AppError(40003, "分页参数不合法")
    effective_page_size = min(int(page_size), PUBLIC_ROOM_MAX_PAGE_SIZE)
    enabled = await is_public_room_enabled(session)
    payload: dict[str, Any] = {
        "enabled": enabled,
        "list": [],
        "page": page,
        "pageSize": effective_page_size,
        "total": 0,
        "hasMore": False,
    }
    if not enabled:
        return payload

    await expire_overdue_rooms(session)
    now = datetime.now()
    cutoff = now - timedelta(hours=WAITING_EXPIRE_HOURS)
    filters = [
        ScriptRoom.status == "waiting",
        ScriptRoom.is_public == 1,
        ScriptRoom.created_at >= cutoff,
    ]
    total_count = int(
        await session.scalar(
            select(func.count()).select_from(ScriptRoom).where(*filters)
        )
        or 0
    )
    total = min(total_count, PUBLIC_ROOM_MAX_RESULTS)
    payload["total"] = total
    offset = (page - 1) * effective_page_size
    if offset >= PUBLIC_ROOM_MAX_RESULTS or offset >= total:
        return payload
    limit = min(effective_page_size, PUBLIC_ROOM_MAX_RESULTS - offset, total - offset)
    rows = list(
        (
            await session.execute(
                select(ScriptRoom, User.nickname)
                .outerjoin(User, User.id == ScriptRoom.host_user_id)
                .where(*filters)
                .order_by(ScriptRoom.updated_at.desc(), ScriptRoom.id.desc())
                .offset(offset)
                .limit(limit)
            )
        ).all()
    )
    room_ids = [room.id for room, _ in rows]
    counts: dict[int, int] = {}
    if room_ids:
        count_rows = await session.execute(
            select(ScriptRoomPlayer.room_id, func.count())
            .where(
                ScriptRoomPlayer.room_id.in_(room_ids),
                ScriptRoomPlayer.status == "active",
            )
            .group_by(ScriptRoomPlayer.room_id)
        )
        counts = {int(room_id): int(count) for room_id, count in count_rows.all()}
    joined_ids: set[int] = set()
    if user is not None and room_ids:
        joined_rows = await session.execute(
            select(ScriptRoomPlayer.room_id).where(
                ScriptRoomPlayer.room_id.in_(room_ids),
                ScriptRoomPlayer.user_id == user.id,
                ScriptRoomPlayer.status == "active",
            )
        )
        joined_ids = {int(room_id) for room_id in joined_rows.scalars().all()}

    items = []
    for room, host_nickname in rows:
        try:
            snapshot = _snapshot(room)
        except AppError:
            continue
        roles = _snapshot_roles(snapshot)
        items.append(
            {
                "roomId": str(room.id),
                "roomCode": room.room_code,
                "scriptId": str(room.script_id),
                "scriptTitle": snapshot.get("title") or "",
                "coverUrl": snapshot.get("coverUrl"),
                "host": {
                    "id": str(room.host_user_id),
                    "nickname": host_nickname or "",
                },
                "playerCount": counts.get(room.id, 0),
                "roleCount": len(roles),
                "createdAt": _dt(room.created_at),
                "updatedAt": _dt(room.updated_at),
                "expiresAt": _dt(room.created_at + timedelta(hours=WAITING_EXPIRE_HOURS))
                if room.created_at
                else None,
                "remainingSeconds": max(
                    0,
                    int(
                        (
                            room.created_at + timedelta(hours=WAITING_EXPIRE_HOURS) - now
                        ).total_seconds()
                    ),
                )
                if room.created_at
                else 0,
                "joined": room.id in joined_ids,
            }
        )
    payload["list"] = items
    payload["hasMore"] = offset + len(items) < total
    return payload


async def set_room_visibility(
    session: AsyncSession,
    room_id: int,
    user: User,
    is_public: bool,
) -> dict[str, Any]:
    room = await _room_or_404(session, room_id, lock=True)
    await _expire_room(session, room)
    await _require_active_member(session, room.id, user.id, lock=True)
    _require_host(room, user)
    if room.status != "waiting":
        raise AppError(42301, "仅等待开始时可以调整房间公开状态")
    target = 1 if is_public else 0
    if is_public and not await is_public_room_enabled(session):
        raise AppError(42301, "公开房间功能已关闭，暂不能公开房间")
    if int(room.is_public or 0) != target:
        room.is_public = target
        room.version += 1
        room.last_active_at = datetime.now()
        await session.commit()
    return await _build_state(session, room, user, _snapshot(room))


async def kick_member(
    session: AsyncSession,
    room_id: int,
    user: User,
    target_user_id_value: Any,
) -> dict[str, Any]:
    room = await _room_or_404(session, room_id, lock=True)
    await _expire_room(session, room)
    await _require_active_member(session, room.id, user.id, lock=True)
    _require_host(room, user)
    if room.status != "waiting":
        raise AppError(42301, "仅等待开始时可以移出成员")
    target_user_id = _parse_payload_id(target_user_id_value, "玩家ID不合法")
    if target_user_id == user.id or target_user_id == room.host_user_id:
        raise AppError(42301, "房主不能移出自己")
    target = await session.scalar(
        select(ScriptRoomPlayer)
        .where(
            ScriptRoomPlayer.room_id == room.id,
            ScriptRoomPlayer.user_id == target_user_id,
        )
        .with_for_update()
    )
    if target is None or target.status != "active":
        raise AppError(40401, "玩家不在房间内")
    if target.is_host or target.user_id == room.host_user_id:
        raise AppError(42301, "房主不能移出自己")
    now = datetime.now()
    target.status = "removed"
    target.character_id = None
    target.left_at = now
    room.version += 1
    room.last_active_at = now
    target_user = await session.get(User, target_user_id)
    session.add(
        OperationLog(
            id=next_id(),
            operator_type="user",
            operator_id=user.id,
            action=f"POST /api/v1/script-rooms/{room.id}/kick",
            target_type="script-rooms",
            target_id=room.id,
            detail={
                "roomCode": room.room_code,
                "roomId": str(room.id),
                "removedUserId": str(target_user_id),
                "removedNickname": (target_user.nickname if target_user else "") or "",
            },
            ip=None,
            user_agent=None,
        )
    )
    await session.commit()
    return await _build_state(session, room, user, _snapshot(room))


async def leave_room(
    session: AsyncSession, room_id: int, user: User
) -> dict[str, Any]:
    room = await _room_or_404(session, room_id, lock=True)
    await _expire_room(session, room)
    member = await _require_active_member(session, room.id, user.id, lock=True)
    if room.status != "waiting":
        raise AppError(42301, "游戏开始后不能退出房间")
    if room.host_user_id == user.id or member.is_host:
        raise AppError(42301, "房主不能退出房间，请解散房间")
    now = datetime.now()
    member.status = "left"
    member.character_id = None
    member.left_at = now
    room.version += 1
    room.last_active_at = now
    await session.commit()
    return {"success": True, "roomId": str(room.id)}


async def dissolve_room(
    session: AsyncSession, room_id: int, user: User
) -> dict[str, Any]:
    room = await _room_or_404(session, room_id, lock=True)
    await _expire_room(session, room)
    await _require_active_member(session, room.id, user.id, lock=True)
    _require_host(room, user)
    if room.status == "dissolved":
        return {"success": True, "roomId": str(room.id)}
    if room.status != "waiting":
        raise AppError(42301, "游戏开始后不能解散房间")
    now = datetime.now()
    room.status = "dissolved"
    room.finished_at = now
    room.version += 1
    room.last_active_at = now
    await session.commit()
    return {"success": True, "roomId": str(room.id)}


async def claim_role(
    session: AsyncSession, room_id: int, user: User, character_id_value: Any
) -> dict[str, Any]:
    room = await _room_or_404(session, room_id, lock=True)
    await _expire_room(session, room)
    member = await _require_active_member(session, room.id, user.id, lock=True)
    if room.status != "waiting":
        raise AppError(42301, "大厅阶段才能选择角色")
    character_id = _parse_payload_id(character_id_value, "角色ID不合法")
    snapshot = _snapshot(room)
    roles = {str(role.get("id")): role for role in _snapshot_roles(snapshot)}
    if str(character_id) not in roles:
        raise AppError(40401, "角色不存在")
    if member.character_id == character_id:
        return await _build_state(session, room, user, snapshot)
    taken = await session.scalar(
        select(ScriptRoomPlayer.id)
        .where(
            ScriptRoomPlayer.room_id == room.id,
            ScriptRoomPlayer.status == "active",
            ScriptRoomPlayer.character_id == character_id,
            ScriptRoomPlayer.user_id != user.id,
        )
        .limit(1)
        .with_for_update()
    )
    if taken is not None:
        raise AppError(42301, "角色已被其他玩家选择")
    member.character_id = character_id
    room.version += 1
    room.last_active_at = datetime.now()
    await session.commit()
    return await _build_state(session, room, user, snapshot)


async def assign_role(
    session: AsyncSession,
    room_id: int,
    user: User,
    user_id_value: Any,
    character_id_value: Any,
) -> dict[str, Any]:
    room = await _room_or_404(session, room_id, lock=True)
    await _expire_room(session, room)
    await _require_active_member(session, room.id, user.id, lock=True)
    _require_host(room, user)
    if room.status != "waiting":
        raise AppError(42301, "大厅阶段才能分配角色")
    target_user_id = _parse_payload_id(user_id_value, "玩家ID不合法")
    character_id = _parse_payload_id(character_id_value, "角色ID不合法")
    snapshot = _snapshot(room)
    roles = {str(role.get("id")): role for role in _snapshot_roles(snapshot)}
    if str(character_id) not in roles:
        raise AppError(40401, "角色不存在")
    target = await session.scalar(
        select(ScriptRoomPlayer)
        .where(
            ScriptRoomPlayer.room_id == room.id,
            ScriptRoomPlayer.user_id == target_user_id,
            ScriptRoomPlayer.status == "active",
        )
        .with_for_update()
    )
    if target is None:
        raise AppError(40401, "玩家不在房间内")
    if target.character_id == character_id:
        return await _build_state(session, room, user, snapshot)
    taken = await session.scalar(
        select(ScriptRoomPlayer.id)
        .where(
            ScriptRoomPlayer.room_id == room.id,
            ScriptRoomPlayer.status == "active",
            ScriptRoomPlayer.character_id == character_id,
            ScriptRoomPlayer.user_id != target.user_id,
        )
        .limit(1)
        .with_for_update()
    )
    if taken is not None:
        raise AppError(42301, "角色已被其他玩家选择")
    target.character_id = character_id
    room.version += 1
    room.last_active_at = datetime.now()
    await session.commit()
    return await _build_state(session, room, user, snapshot)


async def random_roles(
    session: AsyncSession, room_id: int, user: User
) -> dict[str, Any]:
    room = await _room_or_404(session, room_id, lock=True)
    await _expire_room(session, room)
    await _require_active_member(session, room.id, user.id, lock=True)
    _require_host(room, user)
    if room.status != "waiting":
        raise AppError(42301, "大厅阶段才能分配角色")
    snapshot = _snapshot(room)
    roles = _snapshot_roles(snapshot)
    players = await _active_players_locked(session, room.id)
    if len(players) != len(roles):
        raise AppError(42301, f"需要{len(roles)}名玩家全部加入后才能随机分配角色")
    shuffled = list(roles)
    random.SystemRandom().shuffle(shuffled)
    for player in players:
        player.character_id = None
    await session.flush()
    for player, role in zip(players, shuffled, strict=True):
        player.character_id = int(str(role.get("id")))
    room.version += 1
    room.last_active_at = datetime.now()
    await session.commit()
    return await _build_state(session, room, user, snapshot)


async def start_room(
    session: AsyncSession, room_id: int, user: User
) -> dict[str, Any]:
    room = await _room_or_404(session, room_id, lock=True)
    await _expire_room(session, room)
    await _require_active_member(session, room.id, user.id, lock=True)
    _require_host(room, user)
    if room.status != "waiting":
        raise AppError(42301, "当前状态不能开始游戏")
    snapshot = _snapshot(room)
    roles = _snapshot_roles(snapshot)
    active_players = await _active_players_locked(session, room.id)
    if len(active_players) != len(roles):
        raise AppError(42301, f"需要{len(roles)}名玩家全部加入后才能开始游戏")
    assigned = [player.character_id for player in active_players]
    role_ids = {int(str(role.get("id"))) for role in roles}
    if any(item is None for item in assigned) or set(assigned) != role_ids:
        raise AppError(42301, "所有角色必须分配完毕后才能开始游戏")
    now = datetime.now()
    room.status = "playing"
    room.phase = "reading"
    room.current_act_no = 1
    room.started_at = now
    room.version += 1
    room.last_active_at = now
    await session.commit()
    return await _build_state(session, room, user, snapshot)


async def next_phase(
    session: AsyncSession, room_id: int, user: User
) -> dict[str, Any]:
    room = await _room_or_404(session, room_id, lock=True)
    await _expire_room(session, room)
    await _require_active_member(session, room.id, user.id, lock=True)
    _require_host(room, user)
    if room.status != "playing":
        raise AppError(42301, "当前状态不能推进阶段")
    snapshot = _snapshot(room)
    acts = _snapshot_acts(snapshot)
    total_acts = len(acts)
    act_map = {int(act.get("actNo") or 0): act for act in acts}
    current_act = act_map.get(room.current_act_no)
    if current_act is None:
        raise AppError(42301, "当前分幕不存在")
    has_votes = bool(current_act.get("votes"))
    now = datetime.now()

    if room.phase == "reading":
        room.phase = "search"
    elif room.phase == "search":
        room.phase = "discussion"
    elif room.phase == "discussion":
        if has_votes:
            room.phase = "voting"
        else:
            room.phase = "reveal"
            if room.current_act_no == total_acts:
                room.status = "finished"
                room.finished_at = now
    elif room.phase == "voting":
        room.phase = "reveal"
        if room.current_act_no == total_acts:
            room.status = "finished"
            room.finished_at = now
    elif room.phase == "reveal":
        if room.current_act_no >= total_acts:
            raise AppError(42301, "游戏已结束")
        room.current_act_no += 1
        room.phase = "reading"
    else:
        raise AppError(42301, "当前阶段不能推进")

    room.version += 1
    room.last_active_at = now
    await session.commit()
    return await _build_state(session, room, user, snapshot)


async def search_clue(
    session: AsyncSession, room_id: int, user: User, target_value: str
) -> dict[str, Any]:
    room = await _room_or_404(session, room_id, lock=True)
    await _expire_room(session, room)
    member = await _require_active_member(session, room.id, user.id, lock=True)
    if room.status != "playing" or room.phase != "search":
        raise AppError(42301, "当前阶段不能搜证")
    if member.character_id is None:
        raise AppError(42301, "尚未分配角色")
    target = (target_value or "").strip()
    if not target:
        raise AppError(40003, "请选择搜查对象")
    snapshot = _snapshot(room)
    acts = {int(act.get("actNo") or 0): act for act in _snapshot_acts(snapshot)}
    act = acts.get(room.current_act_no)
    if act is None:
        raise AppError(42301, "当前分幕不存在")
    act_no = room.current_act_no
    target_clues = [
        clue
        for clue in (act.get("clues") or [])
        if clue.get("clueType") == "searchable"
        and str(clue.get("searchTarget") or "").strip() == target
    ]
    if not target_clues:
        raise AppError(40003, "搜查对象不存在")

    points_total = int(snapshot.get("searchPointsPerAct") or 1)
    act_search_rows = list(
        (
            await session.execute(
                select(ScriptRoomSearch)
                .where(
                    ScriptRoomSearch.room_id == room.id,
                    ScriptRoomSearch.act_no == act_no,
                )
                .with_for_update()
            )
        )
        .scalars()
        .all()
    )
    used = sum(1 for item in act_search_rows if item.user_id == user.id)
    if used >= points_total:
        raise AppError(42301, "本幕搜证次数已用完")
    found_clue_ids = {str(item.clue_id) for item in act_search_rows}
    target_limit = min(
        int(target_clues[0].get("searchLimit") or 1),
        len(target_clues),
    )
    found_target = sum(
        1 for clue in target_clues if str(clue.get("id")) in found_clue_ids
    )
    if found_target >= target_limit:
        raise AppError(42301, "这里已经搜不到新线索了")
    next_clue = next(
        (
            clue
            for clue in target_clues
            if str(clue.get("id")) not in found_clue_ids
        ),
        None,
    )
    if next_clue is None:
        raise AppError(42301, "这里已经搜不到新线索了")

    search = ScriptRoomSearch(
        id=next_id(),
        room_id=room.id,
        act_no=act_no,
        user_id=user.id,
        clue_id=int(str(next_clue.get("id"))),
        search_target=target,
        is_shared=0,
    )
    session.add(search)
    room.version += 1
    room.last_active_at = datetime.now()
    await session.commit()
    state = await _build_state(session, room, user, snapshot)
    state["searchResult"] = {
        "searchId": str(search.id),
        "clueId": str(next_clue.get("id")),
        "title": next_clue.get("title") or "",
        "content": next_clue.get("content") or "",
        "imageUrls": list(next_clue.get("imageUrls") or []),
        "searchTarget": target,
        "isShared": False,
    }
    return state


async def share_search(
    session: AsyncSession, room_id: int, search_id: int, user: User
) -> dict[str, Any]:
    room = await _room_or_404(session, room_id, lock=True)
    await _expire_room(session, room)
    await _require_active_member(session, room.id, user.id, lock=True)
    if room.status != "playing":
        raise AppError(42301, "当前状态不能公开线索")
    record = await session.scalar(
        select(ScriptRoomSearch)
        .where(ScriptRoomSearch.id == search_id, ScriptRoomSearch.room_id == room.id)
        .with_for_update()
    )
    if record is None:
        raise AppError(40401, "搜证记录不存在")
    if record.user_id != user.id:
        raise AppError(40301, "只能公开自己搜到的线索")
    if record.is_shared:
        return await _state_response(session, room, user)
    record.is_shared = 1
    room.version += 1
    room.last_active_at = datetime.now()
    await session.commit()
    return await _state_response(session, room, user)


async def toggle_task(
    session: AsyncSession,
    room_id: int,
    task_id: int,
    user: User,
    completed: bool,
) -> dict[str, Any]:
    room = await _room_or_404(session, room_id, lock=True)
    await _expire_room(session, room)
    member = await _require_active_member(session, room.id, user.id, lock=True)
    if room.status != "playing":
        raise AppError(42301, "当前状态不能操作任务")
    if member.character_id is None:
        raise AppError(42301, "尚未分配角色")
    snapshot = _snapshot(room)
    acts = {int(act.get("actNo") or 0): act for act in _snapshot_acts(snapshot)}
    act = acts.get(room.current_act_no)
    if act is None:
        raise AppError(42301, "当前分幕不存在")
    task = next(
        (
            item
            for item in (act.get("tasks") or [])
            if str(item.get("id")) == str(task_id)
            and str(item.get("characterId")) == str(member.character_id)
        ),
        None,
    )
    if task is None:
        raise AppError(40401, "任务不存在或不属于当前角色")
    record = await session.scalar(
        select(ScriptRoomTask)
        .where(
            ScriptRoomTask.room_id == room.id,
            ScriptRoomTask.user_id == user.id,
            ScriptRoomTask.task_id == task_id,
        )
        .with_for_update()
    )
    if record is None:
        record = ScriptRoomTask(
            id=next_id(),
            room_id=room.id,
            user_id=user.id,
            task_id=task_id,
            completed=int(completed),
        )
        session.add(record)
    else:
        record.completed = int(completed)
        record.updated_at = datetime.now()
    room.version += 1
    room.last_active_at = datetime.now()
    await session.commit()
    return await _build_state(session, room, user, snapshot)


async def vote(
    session: AsyncSession,
    room_id: int,
    vote_id: int,
    user: User,
    target_value: Any,
) -> dict[str, Any]:
    room = await _room_or_404(session, room_id, lock=True)
    await _expire_room(session, room)
    await _require_active_member(session, room.id, user.id, lock=True)
    if room.status != "playing" or room.phase != "voting":
        raise AppError(42301, "当前阶段不能投票")
    snapshot = _snapshot(room)
    acts = {int(act.get("actNo") or 0): act for act in _snapshot_acts(snapshot)}
    act = acts.get(room.current_act_no)
    if act is None:
        raise AppError(42301, "当前分幕不存在")
    vote_cfg = next(
        (
            item
            for item in (act.get("votes") or [])
            if str(item.get("id")) == str(vote_id)
        ),
        None,
    )
    if vote_cfg is None:
        raise AppError(40401, "投票题不存在")
    target_character_id: int | None
    if target_value is None or str(target_value).strip() == "":
        if not bool(vote_cfg.get("allowAbstain")):
            raise AppError(40003, "该投票不允许弃权")
        target_character_id = None
    else:
        target_character_id = _parse_payload_id(target_value, "投票角色不合法")
        role_ids = {int(str(role.get("id"))) for role in _snapshot_roles(snapshot)}
        if target_character_id not in role_ids:
            raise AppError(40003, "投票角色不存在")
    record = await session.scalar(
        select(ScriptRoomVote)
        .where(
            ScriptRoomVote.room_id == room.id,
            ScriptRoomVote.vote_id == vote_id,
            ScriptRoomVote.user_id == user.id,
        )
        .with_for_update()
    )
    now = datetime.now()
    if record is None:
        record = ScriptRoomVote(
            id=next_id(),
            room_id=room.id,
            vote_id=vote_id,
            user_id=user.id,
            target_character_id=target_character_id,
            created_at=now,
            updated_at=now,
        )
        session.add(record)
    else:
        record.target_character_id = target_character_id
        record.updated_at = now
    room.version += 1
    room.last_active_at = now
    await session.commit()
    return await _build_state(session, room, user, snapshot)
