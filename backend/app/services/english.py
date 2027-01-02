import re
from datetime import datetime
from typing import Any

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models import AdminUser, EnglishPassage, EnglishQuestion, EnglishVocab
from app.schemas.english import (
    EnglishPassageImportRequest,
    EnglishPassageSaveRequest,
    EnglishVocabCreateRequest,
    EnglishVocabUpdateRequest,
)
from app.utils.snowflake import next_id

LEVELS = [
    {"code": "A1", "name": "A1 入门"},
    {"code": "A2", "name": "A2 基础"},
    {"code": "B1", "name": "B1 中级"},
    {"code": "B2", "name": "B2 中高级"},
    {"code": "C1", "name": "C1 高级"},
    {"code": "C2", "name": "C2 精通"},
]
LEVEL_CODES = [item["code"] for item in LEVELS]
LEVEL_NAMES = {item["code"]: item["name"] for item in LEVELS}
TYPE_TEXT = {"cloze": "完形填空", "reading": "阅读理解"}
QUESTION_TYPE_CODES = set(TYPE_TEXT)

PLACEHOLDER_RE = re.compile(r"\[\[(\d+)\]\]")
WORD_RE = re.compile(r"[A-Za-z][A-Za-z'-]*")
VALID_WORD_RE = re.compile(r"^[a-z][a-z' -]*$")

STOP_WORDS = set(
    """
    a an the i you he she it we they me him her us them my your his its our their
    this that these those am is are was were be been being do does did have has had
    will would shall should can could may might must and but or so if because as of
    in on at to for from with by about into over under after before up down out off
    again then than too very not no yes all some any each every other another one two
    three first second next last well just only also really still even ever never
    always often sometimes now here there when where why how what which who whom whose
    """.split()
)

IRREGULAR = {
    "mice": "mouse",
    "men": "man",
    "women": "woman",
    "children": "child",
    "feet": "foot",
    "teeth": "tooth",
    "geese": "goose",
    "went": "go",
    "came": "come",
    "made": "make",
    "took": "take",
    "gave": "give",
    "saw": "see",
    "heard": "hear",
    "ran": "run",
    "ate": "eat",
    "fell": "fall",
    "felt": "feel",
    "found": "find",
    "left": "leave",
    "lost": "lose",
    "sat": "sit",
    "slept": "sleep",
    "spoke": "speak",
    "stood": "stand",
    "told": "tell",
    "thought": "think",
    "woke": "wake",
    "began": "begin",
    "bit": "bite",
    "broke": "break",
    "brought": "bring",
    "did": "do",
    "drank": "drink",
    "drove": "drive",
    "kept": "keep",
    "knew": "know",
    "paid": "pay",
    "said": "say",
    "sold": "sell",
    "sent": "send",
    "shut": "shut",
    "spent": "spend",
    "won": "win",
    "wore": "wear",
    "caught": "catch",
    "taught": "teach",
    "fought": "fight",
    "built": "build",
    "hid": "hide",
    "rose": "rise",
    "became": "become",
    "forgot": "forget",
    "got": "get",
    "had": "have",
}


def dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def parse_passage_id(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, "文章不存在") from exc


def lemmas(token: str) -> list[str]:
    out = [token]
    if token in IRREGULAR:
        out.append(IRREGULAR[token])
    if token.endswith("'s"):
        out.append(token[:-2])
    if token.endswith("ies") and len(token) > 3:
        out.append(token[:-3] + "y")
    if token.endswith("es") and len(token) > 2:
        out.append(token[:-2])
        out.append(token[:-1])
    if token.endswith("s") and not token.endswith("ss") and len(token) > 1:
        out.append(token[:-1])
    if token.endswith("ed") and len(token) > 2:
        out.append(token[:-2])
        out.append(token[:-1])
        if len(token) > 4 and token[-3] == token[-4]:
            out.append(token[:-3])
    if token.endswith("ing") and len(token) > 3:
        out.append(token[:-3])
        out.append(token[:-3] + "e")
        if len(token) > 5 and token[-4] == token[-5]:
            out.append(token[:-4])
    return list(dict.fromkeys(out))


async def build_vocab_hints(
    session: AsyncSession, passage: EnglishPassage
) -> dict[str, dict[str, Any]]:
    text = PLACEHOLDER_RE.sub(" ", passage.content or "")
    surface_map: dict[str, list[str]] = {}
    all_candidates: set[str] = set()
    for token in WORD_RE.findall(text):
        lower = token.lower()
        if lower in STOP_WORDS or len(lower) < 3:
            continue
        if lower not in surface_map:
            cands = lemmas(lower)
            surface_map[lower] = cands
            all_candidates.update(cands)
    if not all_candidates:
        return {}
    rows = await session.execute(
        select(EnglishVocab).where(
            EnglishVocab.word.in_(all_candidates),
            EnglishVocab.level == passage.level,
            EnglishVocab.definition.is_not(None),
            EnglishVocab.definition != "",
        )
    )
    vocab_by_word = {item.word: item for item in rows.scalars().all()}
    hints: dict[str, dict[str, Any]] = {}
    for surface, cands in surface_map.items():
        for cand in cands:
            item = vocab_by_word.get(cand)
            if item is not None:
                hints[surface] = {
                    "word": item.word,
                    "level": item.level,
                    "pos": item.pos or "",
                    "definition": item.definition,
                }
                break
    return hints


def _admin_question_dict(question: EnglishQuestion) -> dict[str, Any]:
    return {
        "id": str(question.id),
        "seq": question.seq,
        "prompt": question.prompt,
        "options": question.options if isinstance(question.options, list) else [],
        "answer": question.answer,
        "explanation": question.explanation,
    }


def _admin_passage_dict(
    passage: EnglishPassage, question_count: int
) -> dict[str, Any]:
    return {
        "id": str(passage.id),
        "title": passage.title,
        "level": passage.level,
        "levelName": LEVEL_NAMES.get(passage.level, passage.level),
        "questionType": passage.question_type,
        "typeText": TYPE_TEXT.get(passage.question_type, passage.question_type),
        "source": passage.source,
        "status": bool(passage.status),
        "sort": passage.sort,
        "questionCount": question_count,
        "wordCount": len(WORD_RE.findall(passage.content or "")),
        "createdAt": dt(passage.created_at),
        "updatedAt": dt(passage.updated_at),
    }


def normalize_passage_payload(
    payload: EnglishPassageSaveRequest,
) -> dict[str, Any]:
    title = payload.title.strip()
    if not title:
        raise AppError(40003, "请输入文章标题")
    content = payload.content.strip()
    if not content:
        raise AppError(40003, "请输入英文正文")
    if not payload.questions:
        raise AppError(40003, "请至少添加一道题目")
    if payload.questionType == "cloze":
        blanks = [int(n) for n in PLACEHOLDER_RE.findall(content)]
        expected = list(range(1, len(payload.questions) + 1))
        if sorted(blanks) != expected:
            raise AppError(
                40003,
                f"完形填空正文中的空位 [[1]]～[[{len(payload.questions)}]] 必须与题目数量一一对应",
            )
    questions: list[dict[str, Any]] = []
    for index, item in enumerate(payload.questions, start=1):
        prompt = item.prompt.strip()
        if not prompt:
            raise AppError(40003, f"第 {index} 题题目不能为空")
        options = [str(option).strip() for option in item.options]
        if len(options) != 4 or any(not option for option in options):
            raise AppError(40003, f"第 {index} 题需要填写 4 个非空选项")
        if item.answer not in {"A", "B", "C", "D"}:
            raise AppError(40003, f"第 {index} 题答案必须为 A/B/C/D")
        questions.append(
            {
                "seq": index,
                "prompt": prompt,
                "options": options,
                "answer": item.answer,
                "explanation": (item.explanation or "").strip() or None,
            }
        )
    translation = (payload.translation or "").strip() or None
    source = (payload.source or "").strip() or None
    return {
        "title": title,
        "level": payload.level,
        "question_type": payload.questionType,
        "source": source,
        "content": content,
        "translation": translation,
        "status": int(payload.status),
        "sort": payload.sort,
        "questions": questions,
    }


async def get_public_levels(session: AsyncSession) -> dict[str, Any]:
    rows = await session.execute(
        select(EnglishPassage.level, EnglishPassage.question_type, func.count())
        .where(EnglishPassage.status == 1)
        .group_by(EnglishPassage.level, EnglishPassage.question_type)
    )
    counts: dict[str, dict[str, int]] = {}
    for level, qtype, count in rows.all():
        bucket = counts.setdefault(level, {"cloze": 0, "reading": 0})
        if qtype in bucket:
            bucket[qtype] = int(count)
    levels = []
    for item in LEVELS:
        bucket = counts.get(item["code"], {"cloze": 0, "reading": 0})
        levels.append(
            {
                "code": item["code"],
                "name": item["name"],
                "counts": bucket,
                "total": bucket["cloze"] + bucket["reading"],
            }
        )
    return {"levels": levels}


async def list_public_passages(
    session: AsyncSession, level: str, question_type: str
) -> dict[str, Any]:
    if level not in LEVEL_NAMES:
        raise AppError(40003, "难度等级参数不合法")
    if question_type not in QUESTION_TYPE_CODES:
        raise AppError(40003, "题型参数不合法")
    filters = [
        EnglishPassage.status == 1,
        EnglishPassage.level == level,
        EnglishPassage.question_type == question_type,
    ]
    passages = list(
        (
            await session.execute(
                select(EnglishPassage)
                .where(*filters)
                .order_by(
                    EnglishPassage.sort.desc(),
                    EnglishPassage.created_at.desc(),
                    EnglishPassage.id.desc(),
                )
            )
        )
        .scalars()
        .all()
    )
    counts: dict[int, int] = {}
    if passages:
        rows = await session.execute(
            select(EnglishQuestion.passage_id, func.count())
            .where(EnglishQuestion.passage_id.in_([item.id for item in passages]))
            .group_by(EnglishQuestion.passage_id)
        )
        counts = {int(pid): int(count) for pid, count in rows.all()}
    items = []
    for item in passages:
        count = counts.get(item.id, 0)
        items.append(
            {
                "id": str(item.id),
                "title": item.title,
                "level": item.level,
                "questionType": item.question_type,
                "typeText": TYPE_TEXT.get(item.question_type, item.question_type),
                "source": item.source,
                "questionCount": count,
                "wordCount": len(WORD_RE.findall(item.content or "")),
            }
        )
    return {"level": level, "levelName": LEVEL_NAMES[level], "questionType": question_type, "list": items}


async def get_public_passage(
    session: AsyncSession, passage_id: int
) -> dict[str, Any]:
    passage = (
        await session.execute(
            select(EnglishPassage).where(
                EnglishPassage.id == passage_id,
                EnglishPassage.status == 1,
            )
        )
    ).scalar_one_or_none()
    if passage is None:
        raise AppError(40401, "文章不存在或已下架")
    questions = list(
        (
            await session.execute(
                select(EnglishQuestion)
                .where(EnglishQuestion.passage_id == passage.id)
                .order_by(EnglishQuestion.seq.asc(), EnglishQuestion.id.asc())
            )
        )
        .scalars()
        .all()
    )
    hints = await build_vocab_hints(session, passage)
    return {
        "id": str(passage.id),
        "title": passage.title,
        "level": passage.level,
        "levelName": LEVEL_NAMES.get(passage.level, passage.level),
        "questionType": passage.question_type,
        "typeText": TYPE_TEXT.get(passage.question_type, passage.question_type),
        "source": passage.source,
        "content": passage.content,
        "translation": passage.translation,
        "vocabHints": hints,
        "questions": [
            {
                "id": str(question.id),
                "seq": question.seq,
                "prompt": question.prompt,
                "options": question.options if isinstance(question.options, list) else [],
                "answer": question.answer,
                "explanation": question.explanation,
            }
            for question in questions
        ],
    }


async def list_admin_passages(
    session: AsyncSession,
    *,
    page: int,
    page_size: int,
    level: str | None = None,
    question_type: str | None = None,
    keyword: str | None = None,
    status: str | None = None,
) -> dict[str, Any]:
    filters = []
    if level and level != "all":
        if level not in LEVEL_NAMES:
            raise AppError(40003, "难度等级参数不合法")
        filters.append(EnglishPassage.level == level)
    if question_type and question_type != "all":
        if question_type not in QUESTION_TYPE_CODES:
            raise AppError(40003, "题型参数不合法")
        filters.append(EnglishPassage.question_type == question_type)
    if keyword and keyword.strip():
        token = f"%{keyword.strip()}%"
        filters.append(
            or_(
                EnglishPassage.title.like(token),
                EnglishPassage.source.like(token),
                EnglishPassage.content.like(token),
            )
        )
    if status in {"0", "1"}:
        filters.append(EnglishPassage.status == int(status))
    total = await session.scalar(
        select(func.count()).select_from(EnglishPassage).where(*filters)
    )
    passages = list(
        (
            await session.execute(
                select(EnglishPassage)
                .where(*filters)
                .order_by(
                    EnglishPassage.sort.desc(),
                    EnglishPassage.created_at.desc(),
                    EnglishPassage.id.desc(),
                )
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        .scalars()
        .all()
    )
    counts: dict[int, int] = {}
    if passages:
        rows = await session.execute(
            select(EnglishQuestion.passage_id, func.count())
            .where(EnglishQuestion.passage_id.in_([item.id for item in passages]))
            .group_by(EnglishQuestion.passage_id)
        )
        counts = {int(pid): int(count) for pid, count in rows.all()}
    return {
        "list": [
            _admin_passage_dict(item, counts.get(item.id, 0)) for item in passages
        ],
        "page": page,
        "pageSize": page_size,
        "total": int(total or 0),
    }


async def _load_admin_passage(
    session: AsyncSession, passage_id: int
) -> EnglishPassage:
    passage = (
        await session.execute(
            select(EnglishPassage)
            .where(EnglishPassage.id == passage_id)
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()
    if passage is None:
        raise AppError(40401, "文章不存在")
    return passage


async def get_admin_passage_detail(
    session: AsyncSession, passage_id: int
) -> dict[str, Any]:
    passage = await _load_admin_passage(session, passage_id)
    questions = list(
        (
            await session.execute(
                select(EnglishQuestion)
                .where(EnglishQuestion.passage_id == passage.id)
                .order_by(EnglishQuestion.seq.asc(), EnglishQuestion.id.asc())
            )
        )
        .scalars()
        .all()
    )
    data = _admin_passage_dict(passage, len(questions))
    data["content"] = passage.content
    data["translation"] = passage.translation
    data["questions"] = [_admin_question_dict(item) for item in questions]
    return data


def _new_questions(passage_id: int, questions: list[dict[str, Any]]) -> list[EnglishQuestion]:
    return [
        EnglishQuestion(
            id=next_id(),
            passage_id=passage_id,
            seq=item["seq"],
            prompt=item["prompt"],
            options=item["options"],
            answer=item["answer"],
            explanation=item["explanation"],
        )
        for item in questions
    ]


async def create_admin_passage(
    session: AsyncSession, admin: AdminUser, payload: EnglishPassageSaveRequest
) -> dict[str, Any]:
    data = normalize_passage_payload(payload)
    passage = EnglishPassage(
        id=next_id(),
        title=data["title"],
        level=data["level"],
        question_type=data["question_type"],
        source=data["source"],
        content=data["content"],
        translation=data["translation"],
        status=data["status"],
        sort=data["sort"],
        created_by=admin.id,
        updated_by=admin.id,
    )
    session.add(passage)
    await session.flush()
    for question in _new_questions(passage.id, data["questions"]):
        session.add(question)
    await session.commit()
    return await get_admin_passage_detail(session, passage.id)


async def update_admin_passage(
    session: AsyncSession,
    admin: AdminUser,
    passage_id: int,
    payload: EnglishPassageSaveRequest,
) -> dict[str, Any]:
    data = normalize_passage_payload(payload)
    passage = await _load_admin_passage(session, passage_id)
    passage.title = data["title"]
    passage.level = data["level"]
    passage.question_type = data["question_type"]
    passage.source = data["source"]
    passage.content = data["content"]
    passage.translation = data["translation"]
    passage.status = data["status"]
    passage.sort = data["sort"]
    passage.updated_by = admin.id
    await session.execute(
        delete(EnglishQuestion).where(EnglishQuestion.passage_id == passage_id)
    )
    for question in _new_questions(passage_id, data["questions"]):
        session.add(question)
    await session.commit()
    return await get_admin_passage_detail(session, passage_id)


async def delete_admin_passage(session: AsyncSession, passage_id: int) -> None:
    await _load_admin_passage(session, passage_id)
    await session.execute(
        delete(EnglishQuestion).where(EnglishQuestion.passage_id == passage_id)
    )
    await session.execute(
        delete(EnglishPassage).where(EnglishPassage.id == passage_id)
    )
    await session.commit()


async def list_admin_vocab(
    session: AsyncSession,
    *,
    page: int,
    page_size: int,
    level: str | None = None,
    keyword: str | None = None,
) -> dict[str, Any]:
    filters = []
    if level and level != "all":
        if level not in LEVEL_NAMES:
            raise AppError(40003, "难度等级参数不合法")
        filters.append(EnglishVocab.level == level)
    if keyword and keyword.strip():
        filters.append(EnglishVocab.word.like(f"%{keyword.strip().lower()}%"))
    total = await session.scalar(
        select(func.count()).select_from(EnglishVocab).where(*filters)
    )
    rows = await session.execute(
        select(EnglishVocab)
        .where(*filters)
        .order_by(EnglishVocab.level.asc(), EnglishVocab.word.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = [
        {
            "word": item.word,
            "level": item.level,
            "pos": item.pos,
            "definition": item.definition,
            "hasDefinition": bool(item.definition),
            "updatedAt": dt(item.updated_at),
        }
        for item in rows.scalars().all()
    ]
    return {
        "list": items,
        "page": page,
        "pageSize": page_size,
        "total": int(total or 0),
    }


async def create_admin_vocab(
    session: AsyncSession, payload: EnglishVocabCreateRequest
) -> dict[str, Any]:
    word = payload.word.strip().lower()
    if not word or not VALID_WORD_RE.fullmatch(word):
        raise AppError(40003, "请输入正确的英文单词或短语")
    existing = (
        await session.execute(select(EnglishVocab).where(EnglishVocab.word == word))
    ).scalar_one_or_none()
    if existing is not None:
        raise AppError(40003, "该单词已存在")
    item = EnglishVocab(
        word=word,
        level=payload.level,
        pos=(payload.pos or "").strip() or None,
        definition=(payload.definition or "").strip() or None,
    )
    session.add(item)
    await session.commit()
    await session.refresh(item)
    return {
        "word": item.word,
        "level": item.level,
        "pos": item.pos,
        "definition": item.definition,
        "hasDefinition": bool(item.definition),
        "updatedAt": dt(item.updated_at),
    }


async def update_admin_vocab(
    session: AsyncSession, word: str, payload: EnglishVocabUpdateRequest
) -> dict[str, Any]:
    key = word.strip().lower()
    item = (
        await session.execute(select(EnglishVocab).where(EnglishVocab.word == key))
    ).scalar_one_or_none()
    if item is None:
        raise AppError(40401, "单词不存在")
    if payload.level is not None:
        item.level = payload.level
    if payload.pos is not None:
        item.pos = payload.pos.strip() or None
    if payload.definition is not None:
        item.definition = payload.definition.strip() or None
    await session.commit()
    await session.refresh(item)
    return {
        "word": item.word,
        "level": item.level,
        "pos": item.pos,
        "definition": item.definition,
        "hasDefinition": bool(item.definition),
        "updatedAt": dt(item.updated_at),
    }


async def import_admin_passages(
    session: AsyncSession, admin: AdminUser, payload: EnglishPassageImportRequest
) -> dict[str, Any]:
    normalized: list[dict[str, Any]] = []
    for index, item in enumerate(payload.passages, start=1):
        try:
            normalized.append(normalize_passage_payload(item))
        except AppError as exc:
            raise AppError(exc.code, f"第 {index} 篇：{exc.message}") from exc

    existing_rows = await session.execute(
        select(
            EnglishPassage.title,
            EnglishPassage.level,
            EnglishPassage.question_type,
        )
    )
    existing = {(row[0], row[1], row[2]) for row in existing_rows.all()}
    imported = 0
    skipped: list[str] = []
    for data in normalized:
        key = (data["title"], data["level"], data["question_type"])
        if key in existing:
            skipped.append(data["title"])
            continue
        passage = EnglishPassage(
            id=next_id(),
            title=data["title"],
            level=data["level"],
            question_type=data["question_type"],
            source=data["source"],
            content=data["content"],
            translation=data["translation"],
            status=data["status"],
            sort=data["sort"],
            created_by=admin.id,
            updated_by=admin.id,
        )
        session.add(passage)
        await session.flush()
        for question in _new_questions(passage.id, data["questions"]):
            session.add(question)
        existing.add(key)
        imported += 1
    await session.commit()
    return {
        "imported": imported,
        "skipped": len(skipped),
        "skippedTitles": skipped,
        "total": len(normalized),
    }
