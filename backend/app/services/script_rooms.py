import json
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models import (
    Script,
    ScriptRoom,
    ScriptRoomPlayer,
    ScriptRoomSearch,
    ScriptRoomVote,
    User,
)
from app.services.c_end_script_rooms import (
    _apply_expire,
    expire_overdue_rooms,
    room_time_fields,
)

ROOM_STATUSES = {"waiting", "playing", "finished", "dissolved"}


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _parse_date(value: str | None, end: bool = False) -> datetime | None:
    if not value or not value.strip():
        return None
    text = value.strip()
    try:
        if len(text) == 10:
            parsed = datetime.strptime(text, "%Y-%m-%d")
            if end:
                return parsed + timedelta(days=1) - timedelta(seconds=1)
            return parsed
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if parsed.tzinfo is not None:
            parsed = parsed.astimezone().replace(tzinfo=None)
        return parsed
    except ValueError as exc:
        raise AppError(40003, "时间筛选参数不合法") from exc


def _parse_snapshot(text: str | None) -> dict[str, Any]:
    if not text:
        return {}
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _snapshot_maps(
    snapshot: dict[str, Any],
) -> tuple[list[dict], dict[str, dict], dict[str, dict], dict[str, dict]]:
    roles = [item for item in (snapshot.get("roles") or []) if isinstance(item, dict)]
    role_map = {str(item.get("id")): item for item in roles}
    clue_map: dict[str, dict] = {}
    vote_map: dict[str, dict] = {}
    for act in snapshot.get("acts") or []:
        if not isinstance(act, dict):
            continue
        act_no = act.get("actNo")
        for clue in act.get("clues") or []:
            if isinstance(clue, dict) and clue.get("id") is not None:
                item = dict(clue)
                item.setdefault("actNo", act_no)
                clue_map[str(clue.get("id"))] = item
        for vote in act.get("votes") or []:
            if isinstance(vote, dict) and vote.get("id") is not None:
                item = dict(vote)
                item.setdefault("actNo", act_no)
                vote_map[str(vote.get("id"))] = item
    return roles, role_map, clue_map, vote_map


def _compute_result(
    room: ScriptRoom,
    snapshot: dict[str, Any],
    roles: list[dict],
    vote_results: list[dict[str, Any]],
) -> dict[str, Any] | None:
    if room.status != "finished" or room.phase != "reveal":
        return None
    total_acts = len(snapshot.get("acts") or [])
    if total_acts and room.current_act_no != total_acts:
        return None
    culprit_vote = next(
        (item for item in vote_results if item.get("isCulpritVote")), None
    )
    result_type = "wrong"
    if culprit_vote is not None:
        counts = culprit_vote.get("counts") or []
        positive = [item for item in counts if item.get("votes", 0) > 0]
        if positive:
            max_votes = max(item["votes"] for item in positive)
            top = [item for item in positive if item["votes"] == max_votes]
            answer_ids = [
                str(role.get("id")) for role in roles if bool(role.get("isAnswer"))
            ]
            if len(top) == 1 and len(answer_ids) == 1 and top[0]["characterId"] == answer_ids[0]:
                result_type = "correct"
    ending_key = "correctEnding" if result_type == "correct" else "wrongEnding"
    ending = snapshot.get(ending_key) or {}
    return {
        "resultType": result_type,
        "endingTitle": ending.get("title") if isinstance(ending, dict) else None,
        "endingContent": ending.get("content") if isinstance(ending, dict) else None,
        "truthContent": snapshot.get("truthContent"),
    }


async def list_script_rooms(
    session: AsyncSession,
    page: int,
    page_size: int,
    keyword: str | None = None,
    status: str | None = None,
    script_id: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict[str, Any]:
    if page < 1 or page_size < 1 or page_size > 100:
        raise AppError(40003, "分页参数不合法")
    await expire_overdue_rooms(session)
    filters = []
    if status and status != "all":
        if status not in ROOM_STATUSES:
            raise AppError(40003, "房间状态参数不合法")
        filters.append(ScriptRoom.status == status)
    if keyword and keyword.strip():
        token = f"%{keyword.strip()}%"
        filters.append(
            or_(
                ScriptRoom.room_code.like(token),
                Script.title.like(token),
                User.nickname.like(token),
            )
        )
    if script_id and script_id.strip():
        try:
            filters.append(ScriptRoom.script_id == int(script_id))
        except (TypeError, ValueError) as exc:
            raise AppError(40003, "剧本ID不合法") from exc
    start_at = _parse_date(date_from)
    end_at = _parse_date(date_to, end=True)
    if start_at and end_at and start_at > end_at:
        raise AppError(40003, "开始时间不能晚于结束时间")
    if start_at:
        filters.append(ScriptRoom.created_at >= start_at)
    if end_at:
        filters.append(ScriptRoom.created_at <= end_at)

    base = (
        select(ScriptRoom, Script.title, User.nickname, User.avatar_url)
        .outerjoin(Script, Script.id == ScriptRoom.script_id)
        .outerjoin(User, User.id == ScriptRoom.host_user_id)
        .where(*filters)
    )
    total = await session.scalar(
        select(func.count())
        .select_from(ScriptRoom)
        .outerjoin(Script, Script.id == ScriptRoom.script_id)
        .outerjoin(User, User.id == ScriptRoom.host_user_id)
        .where(*filters)
    )
    result = await session.execute(
        base.order_by(ScriptRoom.created_at.desc(), ScriptRoom.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = result.all()
    room_ids = [row[0].id for row in rows]
    player_counts: dict[int, int] = {}
    if room_ids:
        count_rows = await session.execute(
            select(ScriptRoomPlayer.room_id, func.count())
            .where(
                ScriptRoomPlayer.room_id.in_(room_ids),
                ScriptRoomPlayer.status == "active",
            )
            .group_by(ScriptRoomPlayer.room_id)
        )
        player_counts = {room_id: int(count) for room_id, count in count_rows.all()}

    items = []
    for room, script_title, host_nickname, host_avatar in rows:
        snapshot = _parse_snapshot(room.script_snapshot)
        roles, _, _, _ = _snapshot_maps(snapshot)
        acts = snapshot.get("acts") or []
        time_fields = room_time_fields(room)
        items.append(
            {
                "id": str(room.id),
                "roomCode": room.room_code,
                "scriptId": str(room.script_id),
                "scriptTitle": snapshot.get("title") or script_title or "",
                "coverUrl": snapshot.get("coverUrl"),
                "status": room.status,
                "phase": room.phase,
                "currentActNo": room.current_act_no,
                "totalActs": len(acts),
                "playerCount": player_counts.get(room.id, 0),
                "roleCount": len(roles),
                "host": {
                    "id": str(room.host_user_id),
                    "nickname": host_nickname or "",
                    "avatarUrl": host_avatar,
                },
                "isPublic": bool(room.is_public),
                "startedAt": _dt(room.started_at),
                "finishedAt": _dt(room.finished_at),
                "lastActiveAt": _dt(room.last_active_at),
                "createdAt": _dt(room.created_at),
                "expiresAt": time_fields["expiresAt"],
                "remainingSeconds": time_fields["remainingSeconds"],
                "updatedAt": _dt(room.updated_at),
            }
        )
    return {
        "list": items,
        "page": page,
        "pageSize": page_size,
        "total": int(total or 0),
    }


async def get_script_room_detail(session: AsyncSession, room_id: int) -> dict[str, Any]:
    room = await session.get(ScriptRoom, room_id)
    if room is None:
        raise AppError(40401, "房间不存在")
    if _apply_expire(room, datetime.now()):
        await session.commit()
        await session.refresh(room)
    snapshot = _parse_snapshot(room.script_snapshot)
    roles, role_map, clue_map, vote_map = _snapshot_maps(snapshot)

    script_title = snapshot.get("title")
    if not script_title:
        script_title = await session.scalar(
            select(Script.title).where(Script.id == room.script_id)
        )

    host_row = (
        await session.execute(
            select(User).where(User.id == room.host_user_id)
        )
    ).scalar_one_or_none()

    player_rows = await session.execute(
        select(ScriptRoomPlayer, User.nickname, User.real_name, User.avatar_url)
        .outerjoin(User, User.id == ScriptRoomPlayer.user_id)
        .where(ScriptRoomPlayer.room_id == room.id)
        .order_by(ScriptRoomPlayer.joined_at.asc(), ScriptRoomPlayer.id.asc())
    )
    players = []
    player_by_user: dict[str, dict[str, Any]] = {}
    for player, nickname, real_name, avatar_url in player_rows.all():
        role = role_map.get(str(player.character_id)) if player.character_id is not None else None
        item = {
            "id": str(player.id),
            "userId": str(player.user_id),
            "nickname": nickname or "",
            "realName": real_name,
            "avatarUrl": avatar_url,
            "characterId": str(player.character_id) if player.character_id is not None else None,
            "characterName": role.get("name") if role else None,
            "isHost": bool(player.is_host),
            "status": player.status,
            "joinedAt": _dt(player.joined_at),
            "leftAt": _dt(player.left_at),
            "lastSeenAt": _dt(player.last_seen_at),
        }
        players.append(item)
        player_by_user[item["userId"]] = item

    active_players = [item for item in players if item["status"] == "active"]
    total_players = len(active_players) or len(players)

    search_rows = await session.execute(
        select(ScriptRoomSearch)
        .where(ScriptRoomSearch.room_id == room.id)
        .order_by(ScriptRoomSearch.act_no.asc(), ScriptRoomSearch.created_at.asc(), ScriptRoomSearch.id.asc())
    )
    searches = []
    for item in search_rows.scalars().all():
        clue = clue_map.get(str(item.clue_id)) or {}
        player = player_by_user.get(str(item.user_id))
        searches.append(
            {
                "id": str(item.id),
                "actNo": item.act_no,
                "userId": str(item.user_id),
                "nickname": player["nickname"] if player else "",
                "characterName": player["characterName"] if player else None,
                "clueId": str(item.clue_id),
                "clueTitle": clue.get("title"),
                "clueContent": clue.get("content"),
                "searchTarget": item.search_target,
                "isShared": bool(item.is_shared),
                "createdAt": _dt(item.created_at),
            }
        )

    vote_rows = await session.execute(
        select(ScriptRoomVote)
        .where(ScriptRoomVote.room_id == room.id)
        .order_by(ScriptRoomVote.vote_id.asc(), ScriptRoomVote.created_at.asc(), ScriptRoomVote.id.asc())
    )
    records_by_vote: dict[str, list[ScriptRoomVote]] = {}
    for record in vote_rows.scalars().all():
        records_by_vote.setdefault(str(record.vote_id), []).append(record)

    vote_results = []
    for vote_id, config in vote_map.items():
        records = records_by_vote.get(vote_id, [])
        counts_map = {str(role.get("id")): 0 for role in roles}
        details = []
        abstain_count = 0
        for record in records:
            target_id = (
                str(record.target_character_id)
                if record.target_character_id is not None
                else None
            )
            if target_id is None:
                abstain_count += 1
            elif target_id in counts_map:
                counts_map[target_id] += 1
            player = player_by_user.get(str(record.user_id))
            target_role = role_map.get(target_id) if target_id else None
            details.append(
                {
                    "userId": str(record.user_id),
                    "nickname": player["nickname"] if player else "",
                    "targetCharacterId": target_id,
                    "targetCharacterName": target_role.get("name") if target_role else None,
                    "abstain": target_id is None,
                    "updatedAt": _dt(record.updated_at),
                }
            )
        vote_results.append(
            {
                "voteId": vote_id,
                "actNo": config.get("actNo"),
                "title": config.get("title") or "",
                "description": config.get("description"),
                "isCulpritVote": bool(config.get("isCulpritVote")),
                "totalPlayers": total_players,
                "submittedCount": len(records),
                "abstainCount": abstain_count,
                "notVotedCount": max(total_players - len(records), 0),
                "counts": [
                    {
                        "characterId": str(role.get("id")),
                        "characterName": role.get("name") or "",
                        "votes": counts_map.get(str(role.get("id")), 0),
                    }
                    for role in roles
                ],
                "details": details,
            }
        )
    # 快照中不存在的历史投票记录也保留在结果末尾，避免数据丢失
    for vote_id, records in records_by_vote.items():
        if vote_id in vote_map:
            continue
        details = []
        for record in records:
            player = player_by_user.get(str(record.user_id))
            details.append(
                {
                    "userId": str(record.user_id),
                    "nickname": player["nickname"] if player else "",
                    "targetCharacterId": (
                        str(record.target_character_id)
                        if record.target_character_id is not None
                        else None
                    ),
                    "targetCharacterName": None,
                    "abstain": record.target_character_id is None,
                    "updatedAt": _dt(record.updated_at),
                }
            )
        vote_results.append(
            {
                "voteId": vote_id,
                "actNo": None,
                "title": "",
                "description": None,
                "isCulpritVote": False,
                "totalPlayers": total_players,
                "submittedCount": len(records),
                "abstainCount": sum(1 for item in records if item.target_character_id is None),
                "notVotedCount": max(total_players - len(records), 0),
                "counts": [],
                "details": details,
            }
        )

    result = _compute_result(room, snapshot, roles, vote_results)
    time_fields = room_time_fields(room)

    return {
        "id": str(room.id),
        "roomCode": room.room_code,
        "scriptId": str(room.script_id),
        "scriptTitle": script_title or "",
        "coverUrl": snapshot.get("coverUrl"),
        "status": room.status,
        "phase": room.phase,
        "currentActNo": room.current_act_no,
        "totalActs": len(snapshot.get("acts") or []),
        "version": room.version,
        "isPublic": bool(room.is_public),
        "host": {
            "id": str(room.host_user_id),
            "nickname": (host_row.nickname if host_row else "") or "",
            "realName": host_row.real_name if host_row else None,
            "avatarUrl": host_row.avatar_url if host_row else None,
        },
        "playerCount": total_players,
        "roleCount": len(roles),
        "roles": [
            {
                "id": str(role.get("id")),
                "name": role.get("name") or "",
                "emoji": role.get("emoji"),
                "isAnswer": bool(role.get("isAnswer")),
            }
            for role in roles
        ],
        "acts": [
            {
                "actNo": act.get("actNo"),
                "title": act.get("title") or "",
            }
            for act in (snapshot.get("acts") or [])
            if isinstance(act, dict)
        ],
        "players": players,
        "searches": searches,
        "votes": vote_results,
        "result": result,
        "startedAt": _dt(room.started_at),
        "finishedAt": _dt(room.finished_at),
        "lastActiveAt": _dt(room.last_active_at),
        "createdAt": _dt(room.created_at),
        "expiresAt": time_fields["expiresAt"],
        "remainingSeconds": time_fields["remainingSeconds"],
        "updatedAt": _dt(room.updated_at),
    }


async def remove_room_player(
    session: AsyncSession,
    room_id: int,
    user_id_value: Any,
) -> dict[str, Any]:
    try:
        target_user_id = int(str(user_id_value).strip())
    except (TypeError, ValueError) as exc:
        raise AppError(40003, "玩家ID不合法") from exc
    room = await session.scalar(
        select(ScriptRoom).where(ScriptRoom.id == room_id).with_for_update()
    )
    if room is None:
        raise AppError(40401, "房间不存在")
    now = datetime.now()
    if _apply_expire(room, now):
        await session.commit()
    if room.status != "waiting":
        raise AppError(42301, "仅等待开始时可以移出成员")
    player = await session.scalar(
        select(ScriptRoomPlayer)
        .where(
            ScriptRoomPlayer.room_id == room.id,
            ScriptRoomPlayer.user_id == target_user_id,
        )
        .with_for_update()
    )
    if player is None or player.status != "active":
        raise AppError(40401, "玩家不在房间内")
    if player.is_host or player.user_id == room.host_user_id:
        raise AppError(42301, "不能移出房主")
    player.status = "removed"
    player.character_id = None
    player.left_at = now
    room.version += 1
    room.last_active_at = now
    await session.commit()
    await session.refresh(room)
    return await get_script_room_detail(session, room.id)
