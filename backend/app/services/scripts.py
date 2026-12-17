from datetime import datetime
from typing import Any

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models import (
    AdminUser,
    Script,
    ScriptAct,
    ScriptCharacter,
    ScriptCharacterAct,
    ScriptClue,
    ScriptEnding,
    ScriptRoom,
    ScriptSoloClue,
    ScriptSoloQuestion,
    ScriptTask,
    ScriptVote,
)
from app.schemas.script import ScriptCreateRequest, ScriptSaveRequest
from app.services.script_validation import validate_publish_detail, validate_save_payload
from app.utils.snowflake import next_id

GAME_MODES = {"multi", "solo"}
DIFFICULTIES = {"easy", "medium", "hard"}
STATUSES = {"draft", "published", "offline"}
JUDGE_OPTIONS = [
    {"key": "true", "text": "正确"},
    {"key": "false", "text": "错误"},
]


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _opt(value: str | None) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _text(value: str | None) -> str:
    return "" if value is None else str(value).strip()


def _basic_dict(script: Script) -> dict[str, Any]:
    return {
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
        "background": script.background,
        "notice": script.notice,
        "searchPointsPerAct": script.search_points_per_act,
        "truthContent": script.truth_content,
        "hostGuide": script.host_guide,
        "status": script.status,
        "sortOrder": script.sort_order,
        "publishedAt": _dt(script.published_at),
        "createdAt": _dt(script.created_at),
        "updatedAt": _dt(script.updated_at),
    }


def _detail_dict(
    script: Script,
    characters: list[ScriptCharacter],
    acts: list[ScriptAct],
    character_acts: list[ScriptCharacterAct],
    clues: list[ScriptClue],
    tasks: list[ScriptTask],
    votes: list[ScriptVote],
    endings: list[ScriptEnding],
    solo_clues: list[ScriptSoloClue],
    solo_questions: list[ScriptSoloQuestion],
) -> dict[str, Any]:
    data = _basic_dict(script)
    character_keys = {item.id: str(item.id) for item in characters}
    act_contents: dict[int, list[dict[str, Any]]] = {}
    for item in character_acts:
        act_contents.setdefault(item.character_id, []).append(
            {"actNo": item.act_no, "content": item.content or ""}
        )
    for items in act_contents.values():
        items.sort(key=lambda row: row["actNo"])

    data["roles"] = [
        {
            "id": str(item.id),
            "key": str(item.id),
            "name": item.name,
            "emoji": item.emoji,
            "avatarUrl": item.avatar_url,
            "publicProfile": item.public_profile,
            "isAnswer": bool(item.is_answer),
            "sortOrder": item.sort_order,
            "actContents": act_contents.get(item.id, []),
        }
        for item in characters
    ]
    data["acts"] = [
        {
            "id": str(item.id),
            "actNo": item.act_no,
            "title": item.title,
            "publicContent": item.public_content,
            "hostTips": item.host_tips,
        }
        for item in acts
    ]
    data["clues"] = [
        {
            "id": str(item.id),
            "actNo": item.act_no,
            "clueType": item.clue_type,
            "characterId": str(item.character_id) if item.character_id is not None else None,
            "characterKey": character_keys.get(item.character_id) if item.character_id is not None else None,
            "title": item.title,
            "content": item.content,
            "imageUrls": item.image_urls or [],
            "searchTarget": item.search_target,
            "searchLimit": item.search_limit,
            "sortOrder": item.sort_order,
        }
        for item in clues
    ]
    data["tasks"] = [
        {
            "id": str(item.id),
            "actNo": item.act_no,
            "characterId": str(item.character_id),
            "characterKey": character_keys.get(item.character_id),
            "title": item.title,
            "description": item.description,
            "sortOrder": item.sort_order,
        }
        for item in tasks
    ]
    data["votes"] = [
        {
            "id": str(item.id),
            "actNo": item.act_no,
            "title": item.title,
            "description": item.description,
            "allowAbstain": bool(item.allow_abstain),
            "isCulpritVote": bool(item.is_culprit_vote),
            "sortOrder": item.sort_order,
        }
        for item in votes
    ]
    data["endings"] = [
        {
            "id": str(item.id),
            "endingType": item.ending_type,
            "title": item.title,
            "content": item.content,
        }
        for item in endings
    ]
    data["soloClues"] = [
        {
            "id": str(item.id),
            "title": item.title,
            "content": item.content,
            "imageUrls": item.image_urls or [],
            "sortOrder": item.sort_order,
        }
        for item in solo_clues
    ]
    data["soloQuestions"] = [
        {
            "id": str(item.id),
            "questionType": item.question_type,
            "prompt": item.prompt,
            "options": item.options or [],
            "correctAnswer": item.correct_answer,
            "explanation": item.explanation or "",
            "score": item.score,
            "sortOrder": item.sort_order,
        }
        for item in solo_questions
    ]
    return data


async def _script_or_404(session: AsyncSession, script_id: int) -> Script:
    script = await session.get(Script, script_id)
    if script is None:
        raise AppError(40401, "剧本不存在")
    return script


async def _load_children(
    session: AsyncSession, script_id: int
) -> tuple[
    list[ScriptCharacter],
    list[ScriptAct],
    list[ScriptCharacterAct],
    list[ScriptClue],
    list[ScriptTask],
    list[ScriptVote],
    list[ScriptEnding],
    list[ScriptSoloClue],
    list[ScriptSoloQuestion],
]:
    async def fetch(model: Any, *order: Any) -> list[Any]:
        result = await session.execute(
            select(model).where(model.script_id == script_id).order_by(*order)
        )
        return list(result.scalars().all())

    characters = await fetch(ScriptCharacter, ScriptCharacter.sort_order, ScriptCharacter.id)
    acts = await fetch(ScriptAct, ScriptAct.act_no, ScriptAct.id)
    character_acts = await fetch(
        ScriptCharacterAct, ScriptCharacterAct.act_no, ScriptCharacterAct.id
    )
    clues = await fetch(ScriptClue, ScriptClue.act_no, ScriptClue.sort_order, ScriptClue.id)
    tasks = await fetch(ScriptTask, ScriptTask.act_no, ScriptTask.sort_order, ScriptTask.id)
    votes = await fetch(ScriptVote, ScriptVote.act_no, ScriptVote.sort_order, ScriptVote.id)
    endings = await fetch(ScriptEnding, ScriptEnding.id)
    solo_clues = await fetch(ScriptSoloClue, ScriptSoloClue.sort_order, ScriptSoloClue.id)
    solo_questions = await fetch(
        ScriptSoloQuestion, ScriptSoloQuestion.sort_order, ScriptSoloQuestion.id
    )
    return (
        characters,
        acts,
        character_acts,
        clues,
        tasks,
        votes,
        endings,
        solo_clues,
        solo_questions,
    )


async def _detail_from_script(
    session: AsyncSession, script: Script
) -> dict[str, Any]:
    children = await _load_children(session, script.id)
    return _detail_dict(script, *children)


async def get_script_detail(session: AsyncSession, script_id: int) -> dict[str, Any]:
    script = await _script_or_404(session, script_id)
    return await _detail_from_script(session, script)


async def list_scripts(
    session: AsyncSession,
    page: int,
    page_size: int,
    game_mode: str | None = None,
    keyword: str | None = None,
    status: str | None = None,
    difficulty: str | None = None,
) -> dict[str, Any]:
    if page < 1 or page_size < 1 or page_size > 100:
        raise AppError(40003, "分页参数不合法")
    filters = []
    if game_mode and game_mode != "all":
        if game_mode not in GAME_MODES:
            raise AppError(40003, "剧本类型参数不合法")
        filters.append(Script.game_mode == game_mode)
    if status and status != "all":
        if status not in STATUSES:
            raise AppError(40003, "剧本状态参数不合法")
        filters.append(Script.status == status)
    if difficulty and difficulty != "all":
        if difficulty not in DIFFICULTIES:
            raise AppError(40003, "剧本难度参数不合法")
        filters.append(Script.difficulty == difficulty)
    if keyword and keyword.strip():
        token = f"%{keyword.strip()}%"
        filters.append(or_(Script.title.like(token), Script.author.like(token)))

    total = await session.scalar(
        select(func.count()).select_from(Script).where(*filters)
    )
    result = await session.execute(
        select(Script)
        .where(*filters)
        .order_by(Script.updated_at.desc(), Script.id.desc())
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

    items = []
    for script in scripts:
        item = _basic_dict(script)
        item["roleCount"] = role_counts.get(script.id, 0)
        item["questionCount"] = question_counts.get(script.id, 0)
        items.append(item)
    return {
        "list": items,
        "page": page,
        "pageSize": page_size,
        "total": int(total or 0),
    }


def _apply_basic_fields(
    script: Script, payload: ScriptCreateRequest | ScriptSaveRequest
) -> None:
    game_mode = script.game_mode
    script.title = _text(payload.title)
    script.subtitle = _opt(payload.subtitle)
    script.cover_url = _opt(payload.coverUrl)
    script.author = _opt(payload.author)
    script.difficulty = payload.difficulty
    script.duration_minutes = payload.durationMinutes
    script.tags = payload.tags or None
    script.summary = _text(payload.summary)
    script.background = _opt(payload.background)
    script.notice = _opt(payload.notice)
    script.truth_content = _opt(payload.truthContent)
    script.sort_order = payload.sortOrder
    if game_mode == "solo":
        script.min_players = 1
        script.max_players = 1
        script.search_points_per_act = 1
        script.host_guide = None
    else:
        script.min_players = payload.minPlayers
        script.max_players = payload.maxPlayers
        script.search_points_per_act = payload.searchPointsPerAct
        script.host_guide = _opt(payload.hostGuide)


async def create_script(
    session: AsyncSession, admin: AdminUser, payload: ScriptCreateRequest
) -> dict[str, Any]:
    script = Script(
        id=next_id(),
        game_mode=payload.gameMode,
        status="draft",
        created_by=admin.id,
        updated_by=admin.id,
    )
    _apply_basic_fields(script, payload)
    session.add(script)
    await session.commit()
    return await get_script_detail(session, script.id)


async def save_script(
    session: AsyncSession,
    admin: AdminUser,
    script_id: int,
    payload: ScriptSaveRequest,
) -> dict[str, Any]:
    script = await _script_or_404(session, script_id)
    game_mode = script.game_mode
    validate_save_payload(game_mode, payload)

    _apply_basic_fields(script, payload)
    script.updated_by = admin.id
    script.updated_at = datetime.now()

    for model in (
        ScriptClue,
        ScriptTask,
        ScriptCharacterAct,
        ScriptAct,
        ScriptVote,
        ScriptEnding,
        ScriptSoloClue,
        ScriptSoloQuestion,
        ScriptCharacter,
    ):
        await session.execute(delete(model).where(model.script_id == script.id))

    if game_mode == "multi":
        role_ids: dict[str, int] = {}
        for role in payload.roles:
            character_id = next_id()
            role_ids[role.key] = character_id
            session.add(
                ScriptCharacter(
                    id=character_id,
                    script_id=script.id,
                    name=_text(role.name),
                    emoji=_opt(role.emoji),
                    avatar_url=_opt(role.avatarUrl),
                    public_profile=_text(role.publicProfile),
                    is_answer=int(role.isAnswer),
                    sort_order=role.sortOrder,
                )
            )
        for act in payload.acts:
            session.add(
                ScriptAct(
                    id=next_id(),
                    script_id=script.id,
                    act_no=act.actNo,
                    title=_text(act.title),
                    public_content=_text(act.publicContent),
                    host_tips=_opt(act.hostTips),
                )
            )
        for role in payload.roles:
            character_id = role_ids[role.key]
            for item in role.actContents:
                content = item.content or ""
                if not content.strip():
                    continue
                session.add(
                    ScriptCharacterAct(
                        id=next_id(),
                        script_id=script.id,
                        character_id=character_id,
                        act_no=item.actNo,
                        content=content.strip(),
                    )
                )
        for clue in payload.clues:
            character_id = None
            if clue.clueType == "private" and clue.characterKey:
                character_id = role_ids[clue.characterKey]
            session.add(
                ScriptClue(
                    id=next_id(),
                    script_id=script.id,
                    act_no=clue.actNo,
                    clue_type=clue.clueType,
                    character_id=character_id,
                    title=_text(clue.title),
                    content=_text(clue.content),
                    image_urls=list(clue.imageUrls) if clue.imageUrls else None,
                    search_target=_opt(clue.searchTarget) if clue.clueType == "searchable" else None,
                    search_limit=clue.searchLimit,
                    sort_order=clue.sortOrder,
                )
            )
        for task in payload.tasks:
            session.add(
                ScriptTask(
                    id=next_id(),
                    script_id=script.id,
                    act_no=task.actNo,
                    character_id=role_ids[task.characterKey],
                    title=_text(task.title),
                    description=_opt(task.description),
                    sort_order=task.sortOrder,
                )
            )
        for vote in payload.votes:
            session.add(
                ScriptVote(
                    id=next_id(),
                    script_id=script.id,
                    act_no=vote.actNo,
                    title=_text(vote.title),
                    description=_opt(vote.description),
                    allow_abstain=int(vote.allowAbstain),
                    is_culprit_vote=int(vote.isCulpritVote),
                    sort_order=vote.sortOrder,
                )
            )
        for ending in payload.endings:
            session.add(
                ScriptEnding(
                    id=next_id(),
                    script_id=script.id,
                    ending_type=ending.endingType,
                    title=_text(ending.title),
                    content=_text(ending.content),
                )
            )
    else:
        for clue in payload.soloClues:
            session.add(
                ScriptSoloClue(
                    id=next_id(),
                    script_id=script.id,
                    title=_text(clue.title),
                    content=_text(clue.content),
                    image_urls=list(clue.imageUrls) if clue.imageUrls else None,
                    sort_order=clue.sortOrder,
                )
            )
        for question in payload.soloQuestions:
            if question.questionType == "judge":
                options = JUDGE_OPTIONS
            else:
                options = [
                    {"key": _text(option.key), "text": _text(option.text)}
                    for option in question.options
                ]
            answer = question.correctAnswer
            if answer is None:
                answer = [] if question.questionType == "multiple" else ""
            elif isinstance(answer, str):
                answer = answer.strip()
            else:
                answer = [_text(item) for item in answer]
            session.add(
                ScriptSoloQuestion(
                    id=next_id(),
                    script_id=script.id,
                    question_type=question.questionType,
                    prompt=_text(question.prompt),
                    options=options,
                    correct_answer=answer,
                    explanation=_opt(question.explanation),
                    score=question.score,
                    sort_order=question.sortOrder,
                )
            )

    await session.commit()
    return await get_script_detail(session, script_id)


async def publish_script(
    session: AsyncSession, admin: AdminUser, script_id: int
) -> dict[str, Any]:
    script = await _script_or_404(session, script_id)
    detail = await _detail_from_script(session, script)
    errors = validate_publish_detail(detail)
    if errors:
        raise AppError(
            42303,
            "剧本发布校验失败：" + "；".join(errors),
            data={"errors": errors},
        )
    was_published = script.status == "published"
    script.status = "published"
    if not was_published or script.published_at is None:
        script.published_at = datetime.now()
    script.updated_by = admin.id
    script.updated_at = datetime.now()
    await session.commit()
    return await get_script_detail(session, script_id)


async def offline_script(
    session: AsyncSession, admin: AdminUser, script_id: int
) -> dict[str, Any]:
    script = await _script_or_404(session, script_id)
    if script.status == "offline":
        return await get_script_detail(session, script_id)
    if script.status != "published":
        raise AppError(42301, "当前状态不允许下架")
    script.status = "offline"
    script.updated_by = admin.id
    script.updated_at = datetime.now()
    await session.commit()
    return await get_script_detail(session, script_id)


async def delete_script(
    session: AsyncSession, admin: AdminUser, script_id: int
) -> None:
    script = await _script_or_404(session, script_id)
    if script.status != "draft":
        raise AppError(42301, "仅草稿剧本允许删除")
    room_count = await session.scalar(
        select(func.count()).select_from(ScriptRoom).where(ScriptRoom.script_id == script.id)
    )
    if room_count:
        raise AppError(40901, "剧本已有游戏房间记录，不能删除")
    await session.delete(script)
    await session.commit()
