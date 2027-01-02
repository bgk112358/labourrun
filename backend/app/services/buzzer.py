"""快抢答：频道、成员、回合、抢答与销毁流程。"""

import asyncio
import copy
import secrets
import time
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.db.session import SessionLocal
from app.models import (
    BuzzerAnswer,
    BuzzerChannel,
    BuzzerDestroyConfirm,
    BuzzerMember,
    BuzzerParticipation,
    BuzzerRound,
    User,
)
from app.schemas.buzzer import (
    BuzzerAnswerRequest,
    BuzzerChannelCreateRequest,
    BuzzerChannelJoinRequest,
    BuzzerInitiatorRequest,
    BuzzerJudgeRequest,
    BuzzerOwnerTransferRequest,
    BuzzerRoundCreateRequest,
)
from app.services.buzzer_ws import hub
from app.utils.snowflake import next_id

ACTIVE_ROUND_STATUSES = ("ready", "running", "judging")
OPTION_KEYS = ("A", "B", "C", "D")
DEFAULT_DURATION_SECONDS = 60
EARLY_PENALTY_MS = 1000
WRONG_PENALTY_MS = 3000
DESTROY_FORCE_MS = 5 * 60 * 1000
MAX_HISTORY = 8

_channel_locks: dict[int, asyncio.Lock] = {}


def now_ms() -> int:
    return int(time.time() * 1000)


def _channel_lock(channel_id: int) -> asyncio.Lock:
    lock = _channel_locks.get(channel_id)
    if lock is None:
        lock = asyncio.Lock()
        _channel_locks[channel_id] = lock
    return lock


def _parse_id(value: Any, message: str = "参数不正确") -> int:
    try:
        return int(str(value))
    except (TypeError, ValueError) as exc:
        raise AppError(40003, message) from exc


def _display_name(user: User | None) -> str:
    if user is None:
        return "微信用户"
    return (user.nickname or "").strip() or "微信用户"


def _avatar_url(user: User | None) -> str:
    return (user.avatar_url or "") if user else ""


def _choice_options(round_obj: BuzzerRound) -> list[dict[str, str]]:
    raw = round_obj.options_json if isinstance(round_obj.options_json, list) else []
    return [{"key": OPTION_KEYS[idx], "text": str(text)} for idx, text in enumerate(raw[:4])]


def _wrong_list(part: BuzzerParticipation | None) -> list[str]:
    if part is None or not part.wrong_options:
        return []
    return [item for item in part.wrong_options.split(",") if item]


async def _fetch_channel(session: AsyncSession, channel_id: int, *, allow_deleted: bool = False) -> BuzzerChannel:
    channel = await session.get(BuzzerChannel, channel_id)
    if channel is None:
        raise AppError(40401, "频道不存在")
    if channel.status == "deleted" and not allow_deleted:
        raise AppError(40401, "频道已销毁")
    return channel


def _require_active_channel(channel: BuzzerChannel) -> None:
    if channel.status == "deleted":
        raise AppError(40401, "频道已销毁")
    if channel.status == "pending_delete":
        raise AppError(40003, "频道待销毁确认中，已暂停活动")


async def _get_member(
    session: AsyncSession,
    channel_id: int,
    user_id: int,
    *,
    active_only: bool = False,
) -> BuzzerMember | None:
    stmt = select(BuzzerMember).where(BuzzerMember.channel_id == channel_id, BuzzerMember.user_id == user_id)
    if active_only:
        stmt = stmt.where(BuzzerMember.active == 1)
    return (await session.execute(stmt)).scalar_one_or_none()


async def _require_active_member(session: AsyncSession, channel_id: int, user_id: int) -> BuzzerMember:
    member = await _get_member(session, channel_id, user_id, active_only=True)
    if member is None:
        raise AppError(40003, "你不在该频道中")
    return member


async def _latest_round(session: AsyncSession, channel_id: int) -> BuzzerRound | None:
    return (
        await session.execute(
            select(BuzzerRound)
            .where(BuzzerRound.channel_id == channel_id)
            .order_by(BuzzerRound.round_no.desc(), BuzzerRound.id.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


def _has_active_round(round_obj: BuzzerRound | None) -> bool:
    return round_obj is not None and round_obj.status in ACTIVE_ROUND_STATUSES


def _text_answers_public(answers: list[tuple[BuzzerAnswer, User]], reveal: bool) -> list[dict[str, Any]]:
    rows = [(a, u) for a, u in answers if a.answer_text is not None]
    rows.sort(
        key=lambda item: (
            item[0].effective_ms if item[0].effective_ms is not None else 10**12,
            item[0].submitted_ms,
            item[0].id,
        )
    )
    result: list[dict[str, Any]] = []
    prev_eff: int | None = None
    prev_rank = 0
    for idx, (answer, user) in enumerate(rows, start=1):
        eff = int(answer.effective_ms or 0)
        if prev_eff is not None and eff == prev_eff:
            rank = prev_rank
        else:
            rank = idx
            prev_rank = rank
            prev_eff = eff
        result.append(
            {
                "id": str(answer.id),
                "userId": str(answer.user_id),
                "nickname": _display_name(user),
                "avatarUrl": _avatar_url(user),
                "answerText": answer.answer_text if reveal else None,
                "hidden": not reveal,
                "penaltyMs": int(answer.penalty_ms or 0),
                "effectiveMs": eff,
                "submittedMs": int(answer.submitted_ms or 0),
                "isCorrect": bool(answer.is_correct),
                "rank": rank,
            }
        )
    return result


def _round_public(
    round_obj: BuzzerRound,
    answers: list[tuple[BuzzerAnswer, User]],
    user_map: dict[int, User],
) -> dict[str, Any]:
    winner = user_map.get(round_obj.winner_user_id) if round_obj.winner_user_id else None
    data: dict[str, Any] = {
        "id": str(round_obj.id),
        "no": round_obj.round_no,
        "type": round_obj.type,
        "status": round_obj.status,
        "durationSeconds": round_obj.duration_seconds,
        "createdAtMs": round_obj.created_at_ms,
        "startAtMs": round_obj.start_at_ms,
        "endAtMs": round_obj.end_at_ms,
        "revealedAtMs": round_obj.revealed_at_ms,
        "finishedAtMs": round_obj.finished_at_ms,
        "finishReason": round_obj.finish_reason,
        "question": None,
        "options": None,
        "correctOption": None,
        "correctAnswerText": None,
        "winnerUserId": str(round_obj.winner_user_id) if round_obj.winner_user_id else None,
        "winnerName": _display_name(winner) if winner else None,
        "winnerAvatarUrl": _avatar_url(winner) if winner else "",
        "answers": None,
        "myState": None,
    }
    if round_obj.status != "ready":
        data["question"] = round_obj.question
        if round_obj.type == "choice":
            data["options"] = _choice_options(round_obj)
    if round_obj.status == "finished":
        if round_obj.type == "choice":
            data["correctOption"] = round_obj.correct_option
        data["correctAnswerText"] = round_obj.correct_answer_text
    if round_obj.type == "text" and round_obj.status in (
        "running",
        "judging",
        "finished",
    ):
        data["answers"] = _text_answers_public(answers, reveal=round_obj.status != "running")
    return data


async def _build_context(session: AsyncSession, channel: BuzzerChannel) -> dict[str, Any]:
    now = now_ms()
    online_ids = hub.online_user_ids(channel.id)

    member_rows = list(
        (
            await session.execute(
                select(BuzzerMember, User)
                .join(User, BuzzerMember.user_id == User.id)
                .where(
                    BuzzerMember.channel_id == channel.id,
                    BuzzerMember.active == 1,
                )
            )
        ).all()
    )
    sorted_members = sorted(
        member_rows,
        key=lambda row: (
            -int(row[0].score or 0),
            int(row[0].total_effective_ms or 0),
            int(row[0].joined_ms or 0),
            int(row[0].id),
        ),
    )
    user_map: dict[int, User] = {}
    viewer_members: dict[int, BuzzerMember] = {}
    leaderboard: list[dict[str, Any]] = []
    prev_score_key: tuple[int, int] | None = None
    prev_rank = 0
    for idx, (member, user) in enumerate(sorted_members, start=1):
        user_map[user.id] = user
        viewer_members[user.id] = member
        score_key = (int(member.score or 0), int(member.total_effective_ms or 0))
        if prev_score_key is not None and score_key == prev_score_key:
            rank = prev_rank
        else:
            rank = idx
            prev_rank = rank
            prev_score_key = score_key
        leaderboard.append(
            {
                "userId": str(user.id),
                "nickname": _display_name(user),
                "avatarUrl": _avatar_url(user),
                "online": user.id in online_ids,
                "isOwner": user.id == channel.owner_id,
                "isInitiator": user.id == channel.initiator_id,
                "score": int(member.score or 0),
                "totalEffectiveMs": int(member.total_effective_ms or 0),
                "rank": rank,
                "joinedMs": int(member.joined_ms or 0),
                "active": True,
            }
        )

    owner = user_map.get(channel.owner_id) or await session.get(User, channel.owner_id)
    if owner:
        user_map[channel.owner_id] = owner
    initiator = user_map.get(channel.initiator_id) or (
        await session.get(User, channel.initiator_id) if channel.initiator_id else None
    )
    if initiator:
        user_map[channel.initiator_id] = initiator

    destroy_info = None
    if channel.status == "pending_delete":
        confirm_rows = list(
            (await session.execute(select(BuzzerDestroyConfirm).where(BuzzerDestroyConfirm.channel_id == channel.id)))
            .scalars()
            .all()
        )
        confirmed_ids = [str(row.user_id) for row in confirm_rows]
        total_members = len(leaderboard)
        destroy_info = {
            "pending": True,
            "requestedAtMs": channel.destroy_requested_at_ms,
            "forceAtMs": channel.destroy_force_at_ms,
            "requestedBy": channel.destroy_requested_by or "",
            "confirmedUserIds": confirmed_ids,
            "confirmedCount": len(confirmed_ids),
            "totalMembers": total_members,
            "allConfirmed": len(confirmed_ids) >= total_members,
            "confirmedByViewer": False,
        }

    round_obj = await _latest_round(session, channel.id)
    parts: dict[int, BuzzerParticipation] = {}
    answers: list[tuple[BuzzerAnswer, User]] = []
    round_data = None
    if round_obj is not None:
        parts = {
            row.user_id: row
            for row in (
                (await session.execute(select(BuzzerParticipation).where(BuzzerParticipation.round_id == round_obj.id)))
                .scalars()
                .all()
            )
        }
        answers = list(
            (
                await session.execute(
                    select(BuzzerAnswer, User)
                    .join(User, BuzzerAnswer.user_id == User.id)
                    .where(BuzzerAnswer.round_id == round_obj.id)
                    .order_by(BuzzerAnswer.submitted_ms.asc(), BuzzerAnswer.id.asc())
                )
            ).all()
        )
        for _, user in answers:
            user_map.setdefault(user.id, user)
        if round_obj.winner_user_id and round_obj.winner_user_id not in user_map:
            winner = await session.get(User, round_obj.winner_user_id)
            if winner:
                user_map[winner.id] = winner
        round_data = _round_public(round_obj, answers, user_map)

    history_rows = list(
        (
            await session.execute(
                select(BuzzerRound)
                .where(
                    BuzzerRound.channel_id == channel.id,
                    BuzzerRound.status == "finished",
                )
                .order_by(BuzzerRound.round_no.desc(), BuzzerRound.id.desc())
                .limit(MAX_HISTORY + 1)
            )
        )
        .scalars()
        .all()
    )
    missing_winner_ids = {
        row.winner_user_id for row in history_rows if row.winner_user_id and row.winner_user_id not in user_map
    }
    if missing_winner_ids:
        for user in (await session.execute(select(User).where(User.id.in_(missing_winner_ids)))).scalars().all():
            user_map[user.id] = user
    history: list[dict[str, Any]] = []
    for row in history_rows:
        if round_obj is not None and row.id == round_obj.id:
            continue
        if len(history) >= MAX_HISTORY:
            break
        winner = user_map.get(row.winner_user_id) if row.winner_user_id else None
        history.append(
            {
                "roundId": str(row.id),
                "no": row.round_no,
                "type": row.type,
                "question": row.question,
                "finishedAtMs": row.finished_at_ms,
                "finishReason": row.finish_reason,
                "winnerUserId": str(row.winner_user_id) if row.winner_user_id else None,
                "winnerName": _display_name(winner) if winner else None,
                "correctOption": row.correct_option if row.type == "choice" else None,
                "correctAnswerText": row.correct_answer_text,
                "options": _choice_options(row) if row.type == "choice" else None,
            }
        )

    total_members = len(leaderboard)
    channel_data = {
        "id": str(channel.id),
        "code": channel.code,
        "name": channel.name,
        "status": channel.status,
        "ownerId": str(channel.owner_id),
        "ownerName": _display_name(owner),
        "initiatorId": str(channel.initiator_id) if channel.initiator_id else None,
        "initiatorName": _display_name(initiator) if initiator else None,
        "memberCount": total_members,
        "onlineCount": len(online_ids & set(viewer_members.keys())),
        "createdAtMs": channel.created_at_ms,
        "destroy": destroy_info,
    }
    base_state = {
        "serverTimeMs": now,
        "channel": channel_data,
        "members": copy.deepcopy(leaderboard),
        "leaderboard": copy.deepcopy(leaderboard),
        "round": round_data,
        "history": history,
        "viewer": None,
    }
    return {
        "now": now,
        "channel": channel,
        "base_state": base_state,
        "round_obj": round_obj,
        "parts": parts,
        "answers": answers,
        "online_ids": online_ids,
        "viewer_members": viewer_members,
        "user_map": user_map,
    }


def _personalize_state(ctx: dict[str, Any], viewer_id: int | None) -> dict[str, Any]:
    data = copy.deepcopy(ctx["base_state"])
    now = now_ms()
    data["serverTimeMs"] = now
    channel: BuzzerChannel = ctx["channel"]
    is_owner = viewer_id is not None and viewer_id == channel.owner_id
    is_initiator = viewer_id is not None and viewer_id == channel.initiator_id
    member = ctx["viewer_members"].get(viewer_id) if viewer_id is not None else None
    data["viewer"] = {
        "userId": str(viewer_id) if viewer_id is not None else None,
        "isOwner": is_owner,
        "isInitiator": is_initiator,
        "isActiveMember": bool(member is not None and member.active == 1),
    }
    if data.get("destroy") is not None and viewer_id is not None:
        data["destroy"]["confirmedByViewer"] = str(viewer_id) in data["destroy"]["confirmedUserIds"]
    round_obj: BuzzerRound | None = ctx["round_obj"]
    if round_obj is not None and data.get("round") is not None:
        rp = data["round"]
        part = ctx["parts"].get(viewer_id) if viewer_id is not None else None
        if is_initiator:
            if round_obj.status == "ready":
                rp["question"] = round_obj.question
                if round_obj.type == "choice":
                    rp["options"] = _choice_options(round_obj)
                    rp["correctOption"] = round_obj.correct_option
            elif round_obj.status == "running" and round_obj.type == "choice":
                rp["correctOption"] = round_obj.correct_option
        if viewer_id is not None:
            early_ms = int(part.early_penalty_ms or 0) if part else 0
            locked_until = None
            if round_obj.type == "choice" and round_obj.status == "running" and round_obj.start_at_ms:
                cand = 0
                if early_ms > 0:
                    cand = int(round_obj.start_at_ms) + EARLY_PENALTY_MS
                if part is not None and part.locked_until_ms:
                    cand = max(cand, int(part.locked_until_ms))
                if cand > now:
                    locked_until = cand
            my_answer: BuzzerAnswer | None = None
            if round_obj.type == "text":
                for answer, _ in ctx["answers"]:
                    if answer.user_id == viewer_id and answer.answer_text is not None:
                        my_answer = answer
                        break
            eligible = bool(
                member is not None
                and member.active == 1
                and int(member.joined_ms or 0) <= int(round_obj.created_at_ms or 0)
                and not is_initiator
            )
            rp["myState"] = {
                "eligible": eligible,
                "isInitiator": is_initiator,
                "earlyPenaltyMs": early_ms,
                "buzzedMs": int(part.buzzed_ms) if part and part.buzzed_ms else None,
                "lockedUntilMs": locked_until,
                "wrongOptions": _wrong_list(part),
                "submitted": bool(my_answer),
                "answerId": str(my_answer.id) if my_answer else None,
                "submittedMs": int(my_answer.submitted_ms) if my_answer else None,
                "effectiveMs": (
                    int(my_answer.effective_ms) if my_answer and my_answer.effective_ms is not None else None
                ),
                "myAnswerText": my_answer.answer_text if my_answer else None,
            }
    return data


async def _state_payloads(
    session: AsyncSession, channel: BuzzerChannel, reason: str
) -> tuple[dict[str, Any], dict[int, dict[str, Any]]]:
    ctx = await _build_context(session, channel)
    default_state = _personalize_state(ctx, None)
    default_payload = {"type": "state", "reason": reason, "data": default_state}
    overrides: dict[int, dict[str, Any]] = {}
    for user_id in ctx["online_ids"]:
        state = _personalize_state(ctx, user_id)
        overrides[user_id] = {"type": "state", "reason": reason, "data": state}
    return default_payload, overrides


async def _broadcast_state(session: AsyncSession, channel: BuzzerChannel, reason: str) -> None:
    default_payload, overrides = await _state_payloads(session, channel, reason)
    await hub.broadcast(channel.id, default_payload, overrides)


async def _state_for_user(session: AsyncSession, channel: BuzzerChannel, user_id: int) -> dict[str, Any]:
    ctx = await _build_context(session, channel)
    return _personalize_state(ctx, user_id)


# ---------------- 频道 ----------------


async def _generate_code(session: AsyncSession) -> str:
    for _ in range(30):
        code = f"{secrets.randbelow(900000) + 100000}"
        exists = await session.scalar(select(func.count()).select_from(BuzzerChannel).where(BuzzerChannel.code == code))
        if not exists:
            return code
    raise AppError(50000, "频道号生成失败，请重试")


async def lobby(session: AsyncSession, user: User) -> list[dict[str, Any]]:
    channels = list(
        (
            await session.execute(
                select(BuzzerChannel)
                .where(BuzzerChannel.status == "active")
                .order_by(BuzzerChannel.created_at_ms.desc(), BuzzerChannel.id.desc())
                .limit(100)
            )
        )
        .scalars()
        .all()
    )
    if not channels:
        return []
    channel_ids = [item.id for item in channels]
    owner_ids = {item.owner_id for item in channels}
    owners = {
        row.id: row for row in ((await session.execute(select(User).where(User.id.in_(owner_ids)))).scalars().all())
    }
    member_rows = list(
        (
            await session.execute(
                select(BuzzerMember).where(
                    BuzzerMember.channel_id.in_(channel_ids),
                    BuzzerMember.active == 1,
                )
            )
        )
        .scalars()
        .all()
    )
    member_counts: dict[int, int] = {}
    joined_ids: set[int] = set()
    for row in member_rows:
        member_counts[row.channel_id] = member_counts.get(row.channel_id, 0) + 1
        if row.user_id == user.id:
            joined_ids.add(row.channel_id)
    rounds = list(
        (
            await session.execute(
                select(BuzzerRound)
                .where(BuzzerRound.channel_id.in_(channel_ids))
                .order_by(BuzzerRound.round_no.desc(), BuzzerRound.id.desc())
            )
        )
        .scalars()
        .all()
    )
    latest_rounds: dict[int, BuzzerRound] = {}
    for row in rounds:
        if row.channel_id not in latest_rounds:
            latest_rounds[row.channel_id] = row
    result = []
    for channel in channels:
        latest = latest_rounds.get(channel.id)
        round_status = latest.status if latest is not None and latest.status in ACTIVE_ROUND_STATUSES else "idle"
        result.append(
            {
                "id": str(channel.id),
                "code": channel.code,
                "name": channel.name,
                "ownerName": _display_name(owners.get(channel.owner_id)),
                "memberCount": member_counts.get(channel.id, 0),
                "onlineCount": hub.online_count(channel.id),
                "roundStatus": round_status,
                "joined": channel.id in joined_ids,
                "createdAtMs": channel.created_at_ms,
            }
        )
    return result


async def create_channel(session: AsyncSession, user: User, payload: BuzzerChannelCreateRequest) -> dict[str, Any]:
    name = payload.name.strip()
    if not name:
        raise AppError(40003, "请输入频道名称")
    now = now_ms()
    code = await _generate_code(session)
    channel = BuzzerChannel(
        id=next_id(),
        code=code,
        name=name,
        owner_id=user.id,
        initiator_id=user.id,
        status="active",
        created_at_ms=now,
    )
    session.add(channel)
    member = BuzzerMember(
        id=next_id(),
        channel_id=channel.id,
        user_id=user.id,
        active=1,
        joined_ms=now,
        score=0,
        total_effective_ms=0,
    )
    session.add(member)
    await session.commit()
    return await _state_for_user(session, channel, user.id)


async def _find_join_channel(session: AsyncSession, payload: BuzzerChannelJoinRequest) -> BuzzerChannel:
    channel = None
    if payload.channelId:
        channel = await session.get(BuzzerChannel, _parse_id(payload.channelId, "频道参数不正确"))
    elif payload.code:
        code = payload.code.strip()
        channel = (await session.execute(select(BuzzerChannel).where(BuzzerChannel.code == code))).scalar_one_or_none()
    if channel is None:
        raise AppError(40401, "频道不存在")
    return channel


async def join_channel(session: AsyncSession, user: User, payload: BuzzerChannelJoinRequest) -> dict[str, Any]:
    channel = await _find_join_channel(session, payload)
    if channel.status == "deleted":
        raise AppError(40401, "频道已销毁")
    member = await _get_member(session, channel.id, user.id, active_only=False)
    if channel.status == "pending_delete":
        if member is not None and member.active == 1:
            return await _state_for_user(session, channel, user.id)
        raise AppError(40003, "频道待销毁确认中，暂不能加入")
    now = now_ms()
    changed = False
    if member is None:
        session.add(
            BuzzerMember(
                id=next_id(),
                channel_id=channel.id,
                user_id=user.id,
                active=1,
                joined_ms=now,
                score=0,
                total_effective_ms=0,
            )
        )
        changed = True
    elif member.active != 1:
        member.active = 1
        member.joined_ms = now
        member.left_ms = None
        changed = True
    if changed:
        await session.commit()
        await _broadcast_state(session, channel, "member_joined")
    return await _state_for_user(session, channel, user.id)


async def get_state(session: AsyncSession, user: User, channel_id: int) -> dict[str, Any]:
    async with _channel_lock(channel_id):
        channel = await _fetch_channel(session, channel_id)
        member = await _get_member(session, channel.id, user.id, active_only=True)
        if member is None:
            raise AppError(40003, "请先加入频道")
        await _maybe_expire_round_locked(session, channel)
        return await _state_for_user(session, channel, user.id)


async def leave_channel(session: AsyncSession, user: User, channel_id: int) -> dict[str, Any]:
    async with _channel_lock(channel_id):
        channel = await _fetch_channel(session, channel_id)
        _require_active_channel(channel)
        if channel.owner_id == user.id:
            raise AppError(40003, "创建人退出前请先转让创建人或解散频道")
        member = await _require_active_member(session, channel.id, user.id)
        member.active = 0
        member.left_ms = now_ms()
        if channel.initiator_id == user.id:
            channel.initiator_id = None
        await session.commit()
        await _broadcast_state(session, channel, "member_left")
    await hub.close_user(channel_id, user.id)
    await notify_presence(channel_id)
    return {"left": True}


async def transfer_owner(
    session: AsyncSession, user: User, channel_id: int, payload: BuzzerOwnerTransferRequest
) -> dict[str, Any]:
    async with _channel_lock(channel_id):
        channel = await _fetch_channel(session, channel_id)
        _require_active_channel(channel)
        if channel.owner_id != user.id:
            raise AppError(40301, "只有创建人可以转让频道")
        target_id = _parse_id(payload.userId, "成员不存在")
        if target_id == user.id:
            raise AppError(40003, "不能转让给自己")
        await _require_active_member(session, channel.id, target_id)
        channel.owner_id = target_id
        await session.commit()
        await _broadcast_state(session, channel, "owner_changed")
        return await _state_for_user(session, channel, user.id)


async def dissolve_channel(session: AsyncSession, user: User, channel_id: int) -> dict[str, Any]:
    async with _channel_lock(channel_id):
        channel = await _fetch_channel(session, channel_id)
        _require_active_channel(channel)
        if channel.owner_id != user.id:
            raise AppError(40301, "只有创建人可以解散频道")
        await _destroy_channel_locked(session, channel, "owner")
    return {"dissolved": True}


async def set_initiator(
    session: AsyncSession, user: User, channel_id: int, payload: BuzzerInitiatorRequest
) -> dict[str, Any]:
    async with _channel_lock(channel_id):
        channel = await _fetch_channel(session, channel_id)
        _require_active_channel(channel)
        if channel.owner_id != user.id:
            raise AppError(40301, "只有创建人可以指定发起人")
        await _maybe_expire_round_locked(session, channel)
        latest = await _latest_round(session, channel.id)
        if _has_active_round(latest):
            raise AppError(40003, "当前有进行中的题目，暂不能更换发起人")
        target_id: int | None = None
        if payload.userId:
            target_id = _parse_id(payload.userId, "成员不存在")
            await _require_active_member(session, channel.id, target_id)
        channel.initiator_id = target_id
        await session.commit()
        await _broadcast_state(session, channel, "initiator_changed")
        return await _state_for_user(session, channel, user.id)


# ---------------- 回合与抢答 ----------------


async def create_round(
    session: AsyncSession, user: User, channel_id: int, payload: BuzzerRoundCreateRequest
) -> dict[str, Any]:
    async with _channel_lock(channel_id):
        channel = await _fetch_channel(session, channel_id)
        _require_active_channel(channel)
        if channel.initiator_id != user.id:
            raise AppError(40301, "只有发起人可以出题")
        await _maybe_expire_round_locked(session, channel)
        latest = await _latest_round(session, channel.id)
        if _has_active_round(latest):
            raise AppError(40003, "当前已有题目进行中，请等待本题结束")
        question = payload.question.strip()
        if not question:
            raise AppError(40003, "请填写题目内容")
        duration = payload.durationSeconds or DEFAULT_DURATION_SECONDS
        options_json: list[str] | None = None
        correct_option: str | None = None
        if payload.type == "choice":
            raw_options = payload.options or []
            cleaned = [str(item).strip() for item in raw_options[:4]]
            while cleaned and not cleaned[-1]:
                cleaned.pop()
            if len(cleaned) < 2:
                raise AppError(40003, "选择题至少需要填写 2 个选项")
            if any(not item for item in cleaned):
                raise AppError(40003, "选项需从 A 开始连续填写，末尾选项可留空")
            if any(len(item) > 100 for item in cleaned):
                raise AppError(40003, "单个选项不能超过 100 字")
            correct = (payload.correctOption or "").strip().upper()
            if correct not in OPTION_KEYS[: len(cleaned)]:
                raise AppError(40003, "请选择正确的选项")
            options_json = cleaned
            correct_option = correct
        now = now_ms()
        max_no = int(
            await session.scalar(select(func.max(BuzzerRound.round_no)).where(BuzzerRound.channel_id == channel.id))
            or 0
        )
        round_obj = BuzzerRound(
            id=next_id(),
            channel_id=channel.id,
            round_no=max_no + 1,
            type=payload.type,
            question=question,
            options_json=options_json,
            correct_option=correct_option,
            duration_seconds=duration,
            status="ready",
            created_by=user.id,
            created_at_ms=now,
        )
        session.add(round_obj)
        await session.commit()
        await _broadcast_state(session, channel, "round_ready")
        return await _state_for_user(session, channel, user.id)


async def _get_round(session: AsyncSession, channel_id: int, round_id: int) -> BuzzerRound:
    round_obj = await session.get(BuzzerRound, round_id)
    if round_obj is None or round_obj.channel_id != channel_id:
        raise AppError(40401, "题目不存在")
    return round_obj


async def _get_or_create_participation(
    session: AsyncSession, round_obj: BuzzerRound, user_id: int, now: int
) -> BuzzerParticipation:
    part = (
        await session.execute(
            select(BuzzerParticipation).where(
                BuzzerParticipation.round_id == round_obj.id,
                BuzzerParticipation.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if part is None:
        part = BuzzerParticipation(
            id=next_id(),
            round_id=round_obj.id,
            channel_id=round_obj.channel_id,
            user_id=user_id,
            early_penalty_ms=0,
        )
        session.add(part)
    return part


async def start_round(session: AsyncSession, user: User, channel_id: int, round_id: int) -> dict[str, Any]:
    async with _channel_lock(channel_id):
        channel = await _fetch_channel(session, channel_id)
        _require_active_channel(channel)
        if channel.initiator_id != user.id:
            raise AppError(40301, "只有发起人可以开始抢答")
        round_obj = await _get_round(session, channel_id, round_id)
        latest = await _latest_round(session, channel_id)
        if latest is None or latest.id != round_obj.id:
            raise AppError(40003, "题目已过期")
        if round_obj.status != "ready":
            raise AppError(40003, "当前题目状态不能开始抢答")
        now = now_ms()
        round_obj.status = "running"
        round_obj.start_at_ms = now
        round_obj.end_at_ms = now + int(round_obj.duration_seconds) * 1000
        await session.commit()
        await _broadcast_state(session, channel, "round_started")
        return await _state_for_user(session, channel, user.id)


async def _maybe_expire_round_locked(session: AsyncSession, channel: BuzzerChannel) -> bool:
    round_obj = await _latest_round(session, channel.id)
    if round_obj is None or round_obj.status != "running":
        return False
    end_at = int(round_obj.end_at_ms or 0)
    if not end_at:
        return False
    now = now_ms()
    if now < end_at:
        return False
    if round_obj.type == "text":
        round_obj.status = "judging"
        round_obj.revealed_at_ms = now
        await session.commit()
        await _broadcast_state(session, channel, "text_timeout")
    else:
        round_obj.status = "finished"
        round_obj.finish_reason = "timeout"
        round_obj.finished_at_ms = now
        round_obj.winner_user_id = None
        await session.commit()
        await _broadcast_state(session, channel, "round_finished")
    return True


async def buzz(session: AsyncSession, user: User, channel_id: int, round_id: int) -> dict[str, Any]:
    async with _channel_lock(channel_id):
        channel = await _fetch_channel(session, channel_id)
        _require_active_channel(channel)
        member = await _require_active_member(session, channel.id, user.id)
        round_obj = await _get_round(session, channel_id, round_id)
        latest = await _latest_round(session, channel_id)
        if latest is None or latest.id != round_obj.id:
            raise AppError(40003, "题目已过期")
        if channel.initiator_id == user.id:
            raise AppError(40003, "发起人不参与本轮抢答")
        if round_obj.status not in ("ready", "running"):
            raise AppError(40003, "本题抢答已结束")
        now = now_ms()
        if round_obj.status == "running" and await _maybe_expire_round_locked(session, channel):
            raise AppError(40003, "本题已结束")
        if int(member.joined_ms or 0) > int(round_obj.created_at_ms or 0):
            raise AppError(40003, "本题加入较晚，仅可观看，下一题开始后可参与")
        part = await _get_or_create_participation(session, round_obj, user.id, now)
        result: dict[str, Any] = {}
        if round_obj.status == "ready":
            if not part.early_penalty_ms:
                part.early_penalty_ms = EARLY_PENALTY_MS
                part.early_tapped_ms = now
            await session.commit()
            result = {"earlyPenalty": True, "penaltyMs": int(part.early_penalty_ms)}
        else:
            if round_obj.type != "text":
                await session.commit()
                result = {"ok": True}
            else:
                if not part.buzzed_ms:
                    part.buzzed_ms = now
                await session.commit()
                result = {"buzzed": True}
        state = await _state_for_user(session, channel, user.id)
        state["actionResult"] = result
        return state


async def submit_answer(
    session: AsyncSession,
    user: User,
    channel_id: int,
    round_id: int,
    payload: BuzzerAnswerRequest,
) -> dict[str, Any]:
    async with _channel_lock(channel_id):
        channel = await _fetch_channel(session, channel_id)
        _require_active_channel(channel)
        member = await _require_active_member(session, channel.id, user.id)
        round_obj = await _get_round(session, channel_id, round_id)
        latest = await _latest_round(session, channel_id)
        if latest is None or latest.id != round_obj.id:
            raise AppError(40003, "题目已过期")
        if channel.initiator_id == user.id:
            raise AppError(40003, "发起人不参与本轮抢答")
        if round_obj.status != "running":
            raise AppError(40003, "当前不在抢答时间内")
        now = now_ms()
        if round_obj.end_at_ms and now >= int(round_obj.end_at_ms):
            await _maybe_expire_round_locked(session, channel)
            raise AppError(40003, "本题已结束")
        if int(member.joined_ms or 0) > int(round_obj.created_at_ms or 0):
            raise AppError(40003, "本题加入较晚，仅可观看，下一题开始后可参与")
        part = await _get_or_create_participation(session, round_obj, user.id, now)
        if round_obj.type == "text":
            if not part.buzzed_ms:
                raise AppError(40003, "请先点击抢答按钮")
            answer_text = (payload.answer or "").strip()
            if not answer_text:
                raise AppError(40003, "请填写答案")
            if len(answer_text) > 300:
                raise AppError(40003, "答案不能超过 300 字")
            exists = (
                await session.execute(
                    select(BuzzerAnswer).where(
                        BuzzerAnswer.round_id == round_obj.id,
                        BuzzerAnswer.user_id == user.id,
                        BuzzerAnswer.answer_text.isnot(None),
                    )
                )
            ).scalar_one_or_none()
            if exists is not None:
                raise AppError(40003, "答案已提交，不可修改")
            penalty_ms = int(part.early_penalty_ms or 0)
            effective_ms = max(0, now - int(round_obj.start_at_ms or now)) + penalty_ms
            answer = BuzzerAnswer(
                id=next_id(),
                round_id=round_obj.id,
                channel_id=channel.id,
                user_id=user.id,
                answer_text=answer_text,
                option=None,
                is_correct=0,
                penalty_ms=penalty_ms,
                effective_ms=effective_ms,
                submitted_ms=now,
            )
            session.add(answer)
            await session.commit()
            await _broadcast_state(session, channel, "text_answer")
            state = await _state_for_user(session, channel, user.id)
            state["actionResult"] = {"submitted": True}
            return state

        # 选择题
        option = (payload.option or "").strip().upper()
        options = _choice_options(round_obj)
        valid_keys = [item["key"] for item in options]
        if option not in valid_keys:
            raise AppError(40003, "请选择有效选项")
        if part.early_penalty_ms and round_obj.start_at_ms:
            early_until = int(round_obj.start_at_ms) + EARLY_PENALTY_MS
            if now < early_until:
                remain = max(1, (early_until - now + 999) // 1000)
                raise AppError(40003, f"抢跑罚时中，请 {remain} 秒后再作答")
        if part.locked_until_ms and now < int(part.locked_until_ms):
            remain = max(1, (int(part.locked_until_ms) - now + 999) // 1000)
            raise AppError(40003, f"答错罚时中，请 {remain} 秒后再作答")
        wrong = _wrong_list(part)
        if option in wrong:
            raise AppError(40003, "该选项已答错，请选择其他选项")
        effective_ms = max(0, now - int(round_obj.start_at_ms or now))
        if option == round_obj.correct_option:
            answer = BuzzerAnswer(
                id=next_id(),
                round_id=round_obj.id,
                channel_id=channel.id,
                user_id=user.id,
                option=option,
                answer_text=None,
                is_correct=1,
                penalty_ms=0,
                effective_ms=effective_ms,
                submitted_ms=now,
            )
            session.add(answer)
            round_obj.status = "finished"
            round_obj.finish_reason = "correct"
            round_obj.winner_user_id = user.id
            round_obj.finished_at_ms = now
            member.score = int(member.score or 0) + 1
            member.total_effective_ms = int(member.total_effective_ms or 0) + effective_ms
            await session.commit()
            await _broadcast_state(session, channel, "round_finished")
            state = await _state_for_user(session, channel, user.id)
            state["actionResult"] = {"correct": True, "effectiveMs": effective_ms}
            return state

        # 答错：记录错误选项并罚时锁定 3 秒
        answer = BuzzerAnswer(
            id=next_id(),
            round_id=round_obj.id,
            channel_id=channel.id,
            user_id=user.id,
            option=option,
            answer_text=None,
            is_correct=0,
            penalty_ms=0,
            effective_ms=effective_ms,
            submitted_ms=now,
        )
        session.add(answer)
        wrong.append(option)
        part.wrong_options = ",".join(sorted(set(wrong)))
        part.locked_until_ms = now + WRONG_PENALTY_MS
        await session.commit()
        state = await _state_for_user(session, channel, user.id)
        state["actionResult"] = {
            "correct": False,
            "lockedUntilMs": int(part.locked_until_ms),
            "wrongOptions": _wrong_list(part),
        }
        return state


async def reveal_round(session: AsyncSession, user: User, channel_id: int, round_id: int) -> dict[str, Any]:
    async with _channel_lock(channel_id):
        channel = await _fetch_channel(session, channel_id)
        _require_active_channel(channel)
        if channel.initiator_id != user.id:
            raise AppError(40301, "只有发起人可以揭晓答案")
        round_obj = await _get_round(session, channel_id, round_id)
        if round_obj.type != "text":
            raise AppError(40003, "选择题无需手动揭晓")
        if round_obj.status != "running":
            raise AppError(40003, "当前题目状态不能揭晓")
        now = now_ms()
        round_obj.status = "judging"
        round_obj.revealed_at_ms = now
        await session.commit()
        await _broadcast_state(session, channel, "text_revealed")
        return await _state_for_user(session, channel, user.id)


async def judge_round(
    session: AsyncSession, user: User, channel_id: int, round_id: int, payload: BuzzerJudgeRequest
) -> dict[str, Any]:
    async with _channel_lock(channel_id):
        channel = await _fetch_channel(session, channel_id)
        _require_active_channel(channel)
        if channel.initiator_id != user.id:
            raise AppError(40301, "只有发起人可以判定答案")
        round_obj = await _get_round(session, channel_id, round_id)
        if round_obj.type != "text":
            raise AppError(40003, "选择题由系统自动判定")
        if round_obj.status != "judging":
            raise AppError(40003, "请先揭晓答案后再判定")
        now = now_ms()
        if payload.none:
            round_obj.status = "finished"
            round_obj.finish_reason = "no_answer"
            round_obj.finished_at_ms = now
            round_obj.winner_user_id = None
            round_obj.correct_answer_text = None
            await session.commit()
            await _broadcast_state(session, channel, "round_finished")
            return await _state_for_user(session, channel, user.id)
        if not payload.answerId:
            raise AppError(40003, "请选择正确用户")
        answer_id = _parse_id(payload.answerId, "答案不存在")
        answer = (
            await session.execute(
                select(BuzzerAnswer).where(
                    BuzzerAnswer.id == answer_id,
                    BuzzerAnswer.round_id == round_obj.id,
                    BuzzerAnswer.answer_text.isnot(None),
                )
            )
        ).scalar_one_or_none()
        if answer is None:
            raise AppError(40401, "答案不存在")
        answer.is_correct = 1
        round_obj.status = "finished"
        round_obj.finish_reason = "judged"
        round_obj.winner_user_id = answer.user_id
        round_obj.correct_answer_text = answer.answer_text
        round_obj.finished_at_ms = now
        member = await _get_member(session, channel.id, answer.user_id)
        if member is not None:
            member.score = int(member.score or 0) + 1
            member.total_effective_ms = int(member.total_effective_ms or 0) + int(answer.effective_ms or 0)
        await session.commit()
        await _broadcast_state(session, channel, "round_finished")
        return await _state_for_user(session, channel, user.id)


# ---------------- 销毁 ----------------


async def _destroy_channel_locked(session: AsyncSession, channel: BuzzerChannel, reason: str) -> None:
    now = now_ms()
    channel.status = "deleted"
    channel.deleted_at_ms = now
    channel.delete_reason = reason
    await session.commit()
    await hub.close_channel(
        channel.id,
        {
            "type": "channel_deleted",
            "data": {"reason": reason, "serverTimeMs": now},
        },
    )


async def confirm_destroy(session: AsyncSession, user: User, channel_id: int) -> dict[str, Any]:
    async with _channel_lock(channel_id):
        channel = await _fetch_channel(session, channel_id)
        if channel.status == "active":
            raise AppError(40003, "频道未处于销毁确认状态")
        await _require_active_member(session, channel.id, user.id)
        now = now_ms()
        existing = (
            await session.execute(
                select(BuzzerDestroyConfirm).where(
                    BuzzerDestroyConfirm.channel_id == channel.id,
                    BuzzerDestroyConfirm.user_id == user.id,
                )
            )
        ).scalar_one_or_none()
        if existing is None:
            session.add(
                BuzzerDestroyConfirm(
                    id=next_id(),
                    channel_id=channel.id,
                    user_id=user.id,
                    confirmed_at_ms=now,
                )
            )
            await session.commit()
        active_ids = set(
            (
                await session.execute(
                    select(BuzzerMember.user_id).where(
                        BuzzerMember.channel_id == channel.id,
                        BuzzerMember.active == 1,
                    )
                )
            )
            .scalars()
            .all()
        )
        confirmed_ids = set(
            (
                await session.execute(
                    select(BuzzerDestroyConfirm.user_id).where(BuzzerDestroyConfirm.channel_id == channel.id)
                )
            )
            .scalars()
            .all()
        )
        if active_ids and active_ids <= confirmed_ids:
            await _destroy_channel_locked(session, channel, "all_confirmed")
            return {"destroyed": True}
        await _broadcast_state(session, channel, "destroy_confirm")
        return await _state_for_user(session, channel, user.id)


async def process_expired_tasks() -> None:
    now = now_ms()
    async with SessionLocal() as session:
        running_channel_ids = list(
            (
                await session.execute(
                    select(BuzzerRound.channel_id)
                    .where(
                        BuzzerRound.status == "running",
                        BuzzerRound.end_at_ms.isnot(None),
                        BuzzerRound.end_at_ms <= now,
                    )
                    .distinct()
                )
            )
            .scalars()
            .all()
        )
        pending_ids = list(
            (
                await session.execute(
                    select(BuzzerChannel.id).where(
                        BuzzerChannel.status == "pending_delete",
                        BuzzerChannel.destroy_force_at_ms.isnot(None),
                        BuzzerChannel.destroy_force_at_ms <= now,
                    )
                )
            )
            .scalars()
            .all()
        )

    for channel_id in running_channel_ids:
        async with _channel_lock(channel_id):
            async with SessionLocal() as session:
                channel = await session.get(BuzzerChannel, channel_id)
                if channel is None or channel.status == "deleted":
                    continue
                round_obj = await _latest_round(session, channel.id)
                if round_obj is not None and round_obj.status == "running":
                    await _maybe_expire_round_locked(session, channel)

    for channel_id in pending_ids:
        async with _channel_lock(channel_id):
            async with SessionLocal() as session:
                channel = await session.get(BuzzerChannel, channel_id)
                if channel is not None and channel.status == "pending_delete":
                    await _destroy_channel_locked(session, channel, "force_timeout")


# ---------------- WebSocket 辅助 ----------------


async def ws_auth_member(
    session: AsyncSession, user_id: int, channel_id: int
) -> tuple[User, BuzzerChannel, BuzzerMember]:
    user = await session.get(User, user_id)
    if user is None or user.status != 1:
        raise AppError(40001, "登录凭证无效")
    channel = await _fetch_channel(session, channel_id)
    member = await _get_member(session, channel.id, user.id, active_only=True)
    if member is None:
        raise AppError(40003, "你不在该频道中")
    return user, channel, member


async def ws_initial_state(session: AsyncSession, user: User, channel_id: int) -> dict[str, Any]:
    async with _channel_lock(channel_id):
        channel = await _fetch_channel(session, channel_id)
        await _require_active_member(session, channel.id, user.id)
        await _maybe_expire_round_locked(session, channel)
        return await _state_for_user(session, channel, user.id)


async def notify_presence(channel_id: int) -> None:
    async with SessionLocal() as session:
        channel = await session.get(BuzzerChannel, channel_id)
        if channel is None or channel.status == "deleted":
            return
        await _broadcast_state(session, channel, "presence")


# ---------------- 后台 ----------------


async def _admin_channel_data(session: AsyncSession, channel: BuzzerChannel) -> dict[str, Any]:
    owner = await session.get(User, channel.owner_id)
    initiator = await session.get(User, channel.initiator_id) if channel.initiator_id else None
    active_members = list(
        (
            await session.execute(
                select(BuzzerMember).where(
                    BuzzerMember.channel_id == channel.id,
                    BuzzerMember.active == 1,
                )
            )
        )
        .scalars()
        .all()
    )
    active_ids = {row.user_id for row in active_members}
    online_ids = hub.online_user_ids(channel.id)
    latest = await _latest_round(session, channel.id)
    confirmed_count = int(
        await session.scalar(
            select(func.count()).select_from(BuzzerDestroyConfirm).where(BuzzerDestroyConfirm.channel_id == channel.id)
        )
        or 0
    )
    if channel.status == "active":
        if latest is not None and latest.status == "ready":
            status_text = "红灯准备"
        elif latest is not None and latest.status == "running":
            status_text = "抢答中"
        elif latest is not None and latest.status == "judging":
            status_text = "待判定"
        else:
            status_text = "等待中"
    elif channel.status == "pending_delete":
        status_text = "待销毁确认"
    else:
        status_text = "已销毁"
    return {
        "id": str(channel.id),
        "code": channel.code,
        "name": channel.name,
        "status": channel.status,
        "statusText": status_text,
        "ownerId": str(channel.owner_id),
        "ownerName": _display_name(owner),
        "initiatorId": str(channel.initiator_id) if channel.initiator_id else None,
        "initiatorName": _display_name(initiator) if initiator else None,
        "memberCount": len(active_members),
        "onlineCount": len(online_ids & active_ids),
        "roundStatus": latest.status if latest else "idle",
        "roundNo": latest.round_no if latest else None,
        "roundType": latest.type if latest else None,
        "roundQuestion": latest.question if latest else None,
        "createdAtMs": channel.created_at_ms,
        "deletedAtMs": channel.deleted_at_ms,
        "deleteReason": channel.delete_reason,
        "destroy": (
            {
                "requestedAtMs": channel.destroy_requested_at_ms,
                "forceAtMs": channel.destroy_force_at_ms,
                "requestedBy": channel.destroy_requested_by or "",
                "confirmedCount": confirmed_count,
                "totalMembers": len(active_members),
            }
            if channel.status == "pending_delete"
            else None
        ),
    }


async def admin_list_channels(
    session: AsyncSession,
    *,
    status: str | None = None,
    keyword: str | None = None,
) -> list[dict[str, Any]]:
    stmt = select(BuzzerChannel)
    if status and status != "all":
        stmt = stmt.where(BuzzerChannel.status == status)
    if keyword and keyword.strip():
        token = f"%{keyword.strip()}%"
        stmt = stmt.where(BuzzerChannel.name.like(token) | BuzzerChannel.code.like(token))
    rows = list(
        (await session.execute(stmt.order_by(BuzzerChannel.created_at_ms.desc(), BuzzerChannel.id.desc()).limit(200)))
        .scalars()
        .all()
    )
    return [await _admin_channel_data(session, item) for item in rows]


async def admin_channel_detail(session: AsyncSession, channel_id: int) -> dict[str, Any]:
    channel = await _fetch_channel(session, channel_id, allow_deleted=True)
    data = await _admin_channel_data(session, channel)
    member_rows = list(
        (
            await session.execute(
                select(BuzzerMember, User)
                .join(User, BuzzerMember.user_id == User.id)
                .where(
                    BuzzerMember.channel_id == channel.id,
                    BuzzerMember.active == 1,
                )
            )
        ).all()
    )
    online_ids = hub.online_user_ids(channel.id)
    members = []
    for member, user in sorted(
        member_rows,
        key=lambda row: (
            -int(row[0].score or 0),
            int(row[0].total_effective_ms or 0),
            int(row[0].joined_ms or 0),
        ),
    ):
        members.append(
            {
                "userId": str(user.id),
                "nickname": _display_name(user),
                "avatarUrl": _avatar_url(user),
                "online": user.id in online_ids,
                "isOwner": user.id == channel.owner_id,
                "isInitiator": user.id == channel.initiator_id,
                "score": int(member.score or 0),
                "totalEffectiveMs": int(member.total_effective_ms or 0),
                "joinedMs": int(member.joined_ms or 0),
            }
        )
    confirm_rows = list(
        (
            await session.execute(
                select(BuzzerDestroyConfirm, User)
                .join(User, BuzzerDestroyConfirm.user_id == User.id)
                .where(BuzzerDestroyConfirm.channel_id == channel.id)
            )
        ).all()
    )
    confirms = [
        {
            "userId": str(user.id),
            "nickname": _display_name(user),
            "confirmedAtMs": int(confirm.confirmed_at_ms),
        }
        for confirm, user in confirm_rows
    ]

    rounds = list(
        (
            await session.execute(
                select(BuzzerRound)
                .where(BuzzerRound.channel_id == channel.id)
                .order_by(BuzzerRound.round_no.desc(), BuzzerRound.id.desc())
                .limit(30)
            )
        )
        .scalars()
        .all()
    )
    rounds_data = []
    if rounds:
        round_ids = [row.id for row in rounds]
        answer_rows = list(
            (
                await session.execute(
                    select(BuzzerAnswer, User)
                    .join(User, BuzzerAnswer.user_id == User.id)
                    .where(BuzzerAnswer.round_id.in_(round_ids))
                    .order_by(BuzzerAnswer.submitted_ms.asc(), BuzzerAnswer.id.asc())
                )
            ).all()
        )
        answers_by_round: dict[int, list[dict[str, Any]]] = {}
        user_map: dict[int, User] = {}
        for answer, user in answer_rows:
            user_map[user.id] = user
            answers_by_round.setdefault(answer.round_id, []).append(
                {
                    "id": str(answer.id),
                    "userId": str(user.id),
                    "nickname": _display_name(user),
                    "option": answer.option,
                    "answerText": answer.answer_text,
                    "isCorrect": bool(answer.is_correct),
                    "penaltyMs": int(answer.penalty_ms or 0),
                    "effectiveMs": answer.effective_ms,
                    "submittedMs": int(answer.submitted_ms or 0),
                }
            )
        missing_ids = {
            row.winner_user_id for row in rounds if row.winner_user_id and row.winner_user_id not in user_map
        }
        if missing_ids:
            for user in (await session.execute(select(User).where(User.id.in_(missing_ids)))).scalars().all():
                user_map[user.id] = user
        creator_ids = {row.created_by for row in rounds if row.created_by not in user_map}
        if creator_ids:
            for user in (await session.execute(select(User).where(User.id.in_(creator_ids)))).scalars().all():
                user_map[user.id] = user
        for row in rounds:
            winner = user_map.get(row.winner_user_id) if row.winner_user_id else None
            creator = user_map.get(row.created_by)
            rounds_data.append(
                {
                    "id": str(row.id),
                    "no": row.round_no,
                    "type": row.type,
                    "question": row.question,
                    "options": _choice_options(row) if row.type == "choice" else None,
                    "correctOption": row.correct_option,
                    "durationSeconds": row.duration_seconds,
                    "status": row.status,
                    "createdBy": str(row.created_by),
                    "createdByName": _display_name(creator),
                    "createdAtMs": row.created_at_ms,
                    "startAtMs": row.start_at_ms,
                    "endAtMs": row.end_at_ms,
                    "revealedAtMs": row.revealed_at_ms,
                    "finishedAtMs": row.finished_at_ms,
                    "finishReason": row.finish_reason,
                    "winnerUserId": (str(row.winner_user_id) if row.winner_user_id else None),
                    "winnerName": _display_name(winner) if winner else None,
                    "correctAnswerText": row.correct_answer_text,
                    "answers": answers_by_round.get(row.id, []),
                }
            )
    data["members"] = members
    data["confirms"] = confirms
    data["rounds"] = rounds_data
    data["onlineUserIds"] = [str(uid) for uid in sorted(online_ids)]
    return data


async def admin_request_destroy(session: AsyncSession, channel_id: int, admin_name: str) -> dict[str, Any]:
    async with _channel_lock(channel_id):
        channel = await _fetch_channel(session, channel_id)
        if channel.status == "deleted":
            raise AppError(40003, "频道已销毁")
        if channel.status == "pending_delete":
            raise AppError(40003, "频道已在销毁确认中")
        now = now_ms()
        active_count = int(
            await session.scalar(
                select(func.count())
                .select_from(BuzzerMember)
                .where(
                    BuzzerMember.channel_id == channel.id,
                    BuzzerMember.active == 1,
                )
            )
            or 0
        )
        await session.execute(delete(BuzzerDestroyConfirm).where(BuzzerDestroyConfirm.channel_id == channel.id))
        if active_count == 0:
            await _destroy_channel_locked(session, channel, "admin_empty")
            return await _admin_channel_data(session, channel)
        channel.status = "pending_delete"
        channel.destroy_requested_at_ms = now
        channel.destroy_force_at_ms = now + DESTROY_FORCE_MS
        channel.destroy_requested_by = (admin_name or "管理员")[:64]
        await session.commit()
        await _broadcast_state(session, channel, "destroy_requested")
        return await _admin_channel_data(session, channel)


async def admin_cancel_destroy(session: AsyncSession, channel_id: int) -> dict[str, Any]:
    async with _channel_lock(channel_id):
        channel = await _fetch_channel(session, channel_id)
        if channel.status != "pending_delete":
            raise AppError(40003, "频道不在销毁确认中")
        channel.status = "active"
        channel.destroy_requested_at_ms = None
        channel.destroy_force_at_ms = None
        channel.destroy_requested_by = None
        await session.execute(delete(BuzzerDestroyConfirm).where(BuzzerDestroyConfirm.channel_id == channel.id))
        await session.commit()
        await _broadcast_state(session, channel, "destroy_cancelled")
        return await _admin_channel_data(session, channel)
