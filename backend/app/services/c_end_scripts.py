from datetime import datetime
from typing import Any

from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models import (
    Script,
    ScriptCharacter,
    ScriptSoloAttempt,
    ScriptSoloClue,
    ScriptSoloQuestion,
    User,
)
from app.utils.snowflake import next_id

DIFFICULTIES = {"easy", "medium", "hard"}


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _page_args(page: int, page_size: int) -> tuple[int, int]:
    if page < 1 or page_size < 1 or page_size > 50:
        raise AppError(40003, "分页参数不合法")
    return page, page_size


async def list_published_scripts(
    session: AsyncSession,
    game_mode: str | None,
    keyword: str | None,
    difficulty: str | None,
    players: str | None,
    tag: str | None,
    page: int,
    page_size: int,
    user: User | None = None,
) -> dict[str, Any]:
    page, page_size = _page_args(page, page_size)
    mode = (game_mode or "multi").strip()
    if mode not in {"multi", "solo"}:
        raise AppError(40003, "剧本类型参数不合法")

    filters = [Script.status == "published", Script.game_mode == mode]
    if keyword and keyword.strip():
        text = keyword.strip()
        if len(text) > 50:
            raise AppError(40003, "搜索关键词过长")
        token = f"%{text}%"
        filters.append(
            or_(
                Script.title.like(token),
                Script.subtitle.like(token),
                Script.summary.like(token),
            )
        )
    if difficulty and difficulty != "all":
        if difficulty not in DIFFICULTIES:
            raise AppError(40003, "剧本难度参数不合法")
        filters.append(Script.difficulty == difficulty)
    if tag and tag.strip():
        text = tag.strip()
        if len(text) > 20:
            raise AppError(40003, "标签参数不合法")
        filters.append(cast(Script.tags, String).like(f'%"{text}"%'))
    if players is not None and str(players).strip() not in {"", "all"}:
        try:
            player_count = int(str(players).strip())
        except (TypeError, ValueError) as exc:
            raise AppError(40003, "人数参数不合法") from exc
        if not 1 <= player_count <= 12:
            raise AppError(40003, "人数参数不合法")
        filters.append(Script.min_players <= player_count)
        filters.append(Script.max_players >= player_count)

    total = await session.scalar(
        select(func.count()).select_from(Script).where(*filters)
    )
    result = await session.execute(
        select(Script)
        .where(*filters)
        .order_by(Script.published_at.desc(), Script.sort_order.asc(), Script.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    scripts = list(result.scalars().all())
    ids = [item.id for item in scripts]
    role_counts: dict[int, int] = {}
    question_counts: dict[int, int] = {}
    if ids:
        rows = await session.execute(
            select(ScriptCharacter.script_id, func.count())
            .where(ScriptCharacter.script_id.in_(ids))
            .group_by(ScriptCharacter.script_id)
        )
        role_counts = {script_id: int(count) for script_id, count in rows.all()}
        rows = await session.execute(
            select(ScriptSoloQuestion.script_id, func.count())
            .where(ScriptSoloQuestion.script_id.in_(ids))
            .group_by(ScriptSoloQuestion.script_id)
        )
        question_counts = {script_id: int(count) for script_id, count in rows.all()}

    best_scores: dict[int, tuple[int | None, int]] = {}
    if mode == "solo" and user is not None and ids:
        rows = await session.execute(
            select(
                ScriptSoloAttempt.script_id,
                func.max(ScriptSoloAttempt.score),
                func.count(),
            )
            .where(
                ScriptSoloAttempt.script_id.in_(ids),
                ScriptSoloAttempt.user_id == user.id,
            )
            .group_by(ScriptSoloAttempt.script_id)
        )
        for script_id, best, count in rows.all():
            best_scores[script_id] = (
                int(best) if best is not None else None,
                int(count or 0),
            )

    items = []
    for script in scripts:
        item = {
            "id": str(script.id),
            "gameMode": script.game_mode,
            "title": script.title,
            "subtitle": script.subtitle,
            "coverUrl": script.cover_url,
            "author": script.author,
            "difficulty": script.difficulty,
            "durationMinutes": script.duration_minutes,
            "minPlayers": script.min_players,
            "maxPlayers": script.max_players,
            "roleCount": role_counts.get(script.id, 0),
            "questionCount": question_counts.get(script.id, 0),
            "tags": script.tags or [],
            "summary": script.summary,
            "publishedAt": _dt(script.published_at),
        }
        if mode == "solo":
            best, count = best_scores.get(script.id, (None, 0))
            item["myBestScore"] = best
            item["myAttemptCount"] = count
        items.append(item)
    return {
        "list": items,
        "page": page,
        "pageSize": page_size,
        "total": int(total or 0),
    }


async def get_published_script(
    session: AsyncSession, script_id: int, user: User | None
) -> dict[str, Any]:
    script = await session.get(Script, script_id)
    if script is None or script.status != "published":
        raise AppError(40401, "剧本不存在或已下架")

    base: dict[str, Any] = {
        "id": str(script.id),
        "gameMode": script.game_mode,
        "title": script.title,
        "subtitle": script.subtitle,
        "coverUrl": script.cover_url,
        "author": script.author,
        "difficulty": script.difficulty,
        "durationMinutes": script.duration_minutes,
        "minPlayers": script.min_players,
        "maxPlayers": script.max_players,
        "tags": script.tags or [],
        "summary": script.summary,
        "notice": script.notice,
        "publishedAt": _dt(script.published_at),
    }

    if script.game_mode == "multi":
        role_rows = await session.execute(
            select(ScriptCharacter)
            .where(ScriptCharacter.script_id == script.id)
            .order_by(ScriptCharacter.sort_order.asc(), ScriptCharacter.id.asc())
        )
        roles = list(role_rows.scalars().all())
        base["background"] = script.background
        base["roleCount"] = len(roles)
        base["roles"] = [
            {
                "id": str(item.id),
                "name": item.name,
                "emoji": item.emoji,
                "avatarUrl": item.avatar_url,
                "publicProfile": item.public_profile,
            }
            for item in roles
        ]
        return base

    clue_rows = await session.execute(
        select(ScriptSoloClue)
        .where(ScriptSoloClue.script_id == script.id)
        .order_by(ScriptSoloClue.sort_order.asc(), ScriptSoloClue.id.asc())
    )
    question_rows = await session.execute(
        select(ScriptSoloQuestion)
        .where(ScriptSoloQuestion.script_id == script.id)
        .order_by(ScriptSoloQuestion.sort_order.asc(), ScriptSoloQuestion.id.asc())
    )
    questions = list(question_rows.scalars().all())
    best_score = None
    attempt_count = 0
    if user is not None:
        stats = await session.execute(
            select(func.max(ScriptSoloAttempt.score), func.count())
            .where(
                ScriptSoloAttempt.script_id == script.id,
                ScriptSoloAttempt.user_id == user.id,
            )
        )
        best, count = stats.one()
        best_score = int(best) if best is not None else None
        attempt_count = int(count or 0)

    base["background"] = script.background
    base["soloClues"] = [
        {
            "id": str(item.id),
            "title": item.title,
            "content": item.content,
            "imageUrls": item.image_urls or [],
            "sortOrder": item.sort_order,
        }
        for item in clue_rows.scalars().all()
    ]
    base["questions"] = [
        {
            "id": str(item.id),
            "questionType": item.question_type,
            "prompt": item.prompt,
            "options": item.options or [],
            "score": item.score,
            "sortOrder": item.sort_order,
        }
        for item in questions
    ]
    base["questionCount"] = len(questions)
    base["totalScore"] = sum(item.score for item in questions)
    base["myBestScore"] = best_score
    base["myAttemptCount"] = attempt_count
    return base


def _empty_answer(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, list):
        return len(value) == 0
    return False


def _option_keys(question: ScriptSoloQuestion) -> set[str]:
    if question.question_type == "judge":
        return {"true", "false"}
    options = question.options or []
    return {
        str(item.get("key", "")).strip()
        for item in options
        if isinstance(item, dict) and str(item.get("key", "")).strip()
    }


async def submit_solo_answer(
    session: AsyncSession,
    script_id: int,
    user: User,
    answers: dict[str, Any],
) -> dict[str, Any]:
    script = await session.get(Script, script_id)
    if script is None or script.status != "published":
        raise AppError(40401, "剧本不存在或已下架")
    if script.game_mode != "solo":
        raise AppError(40003, "该剧本不是单人推理")

    result = await session.execute(
        select(ScriptSoloQuestion)
        .where(ScriptSoloQuestion.script_id == script.id)
        .order_by(ScriptSoloQuestion.sort_order.asc(), ScriptSoloQuestion.id.asc())
    )
    questions = list(result.scalars().all())
    if not questions:
        raise AppError(42301, "该剧本暂无题目")

    normalized_input = {str(key).strip(): value for key, value in answers.items()}
    question_map = {str(item.id): item for item in questions}
    unknown = [key for key in normalized_input if key not in question_map]
    if unknown:
        raise AppError(40003, "答案中包含未知题目")

    missing = [
        index
        for index, question in enumerate(questions, start=1)
        if _empty_answer(normalized_input.get(str(question.id)))
    ]
    if missing:
        raise AppError(40003, f"还有{len(missing)}题未作答，请完成后再提交")

    normalized_answers: dict[str, Any] = {}
    items = []
    score = 0
    correct_count = 0
    total_score = 0

    for index, question in enumerate(questions, start=1):
        raw = normalized_input.get(str(question.id))
        keys = _option_keys(question)
        total_score += int(question.score)
        explanation = question.explanation or ""

        if question.question_type == "single":
            if not isinstance(raw, str):
                raise AppError(40003, f"第{index}题答案格式不正确")
            value = raw.strip()
            if value not in keys:
                raise AppError(40003, f"第{index}题答案格式不正确")
            correct_value = str(question.correct_answer or "").strip()
            is_correct = value == correct_value
            my_answer: Any = value
            correct_answer: Any = correct_value
        elif question.question_type == "multiple":
            if not isinstance(raw, list):
                raise AppError(40003, f"第{index}题答案格式不正确")
            selected = []
            for item in raw:
                if not isinstance(item, str):
                    raise AppError(40003, f"第{index}题答案格式不正确")
                key = item.strip()
                if not key or key not in keys:
                    raise AppError(40003, f"第{index}题答案格式不正确")
                if key not in selected:
                    selected.append(key)
            if not selected:
                raise AppError(40003, f"第{index}题答案格式不正确")
            correct_raw = question.correct_answer
            if isinstance(correct_raw, list):
                correct_list = [str(item).strip() for item in correct_raw]
            elif isinstance(correct_raw, str):
                correct_list = [correct_raw.strip()]
            else:
                correct_list = []
            is_correct = set(selected) == set(correct_list)
            my_answer = selected
            correct_answer = correct_list
        elif question.question_type == "judge":
            if isinstance(raw, bool):
                value = "true" if raw else "false"
            elif isinstance(raw, str):
                value = raw.strip()
            else:
                raise AppError(40003, f"第{index}题答案格式不正确")
            if value not in {"true", "false"}:
                raise AppError(40003, f"第{index}题答案格式不正确")
            correct_value = str(question.correct_answer or "").strip()
            is_correct = value == correct_value
            my_answer = value
            correct_answer = correct_value
        else:
            raise AppError(40003, f"第{index}题题型不合法")

        gained = int(question.score) if is_correct else 0
        score += gained
        if is_correct:
            correct_count += 1
        normalized_answers[str(question.id)] = my_answer
        items.append(
            {
                "questionId": str(question.id),
                "correct": is_correct,
                "myAnswer": my_answer,
                "correctAnswer": correct_answer,
                "score": int(question.score),
                "gainedScore": gained,
                "explanation": explanation,
            }
        )

    attempt = ScriptSoloAttempt(
        id=next_id(),
        script_id=script.id,
        user_id=user.id,
        answers=normalized_answers,
        score=score,
        total_score=total_score,
        correct_count=correct_count,
        question_count=len(questions),
    )
    session.add(attempt)
    await session.commit()
    return {
        "attemptId": str(attempt.id),
        "score": score,
        "totalScore": total_score,
        "correctCount": correct_count,
        "questionCount": len(questions),
        "items": items,
        "truthContent": script.truth_content or "",
    }
