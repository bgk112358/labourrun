from datetime import datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models import PersonalityQuestion, PersonalityResult, PersonalityType, User
from app.schemas.personality import (
    PersonalitySubmitRequest,
    PersonalityTypeUpdateRequest,
)
from app.utils.snowflake import next_id

DIMENSIONS = [
    {"key": "IE", "left": "E", "leftName": "外向", "right": "I", "rightName": "内向"},
    {"key": "SN", "left": "S", "leftName": "实感", "right": "N", "rightName": "直觉"},
    {"key": "TF", "left": "T", "leftName": "思考", "right": "F", "rightName": "情感"},
    {"key": "JP", "left": "J", "leftName": "判断", "right": "P", "rightName": "知觉"},
]

TYPE_EMOJI = {
    "INTJ": "🧭",
    "INTP": "💡",
    "ENTJ": "👑",
    "ENTP": "🎪",
    "INFJ": "🌙",
    "INFP": "🌷",
    "ENFJ": "🌟",
    "ENFP": "🎈",
    "ISTJ": "📋",
    "ISFJ": "🧸",
    "ESTJ": "🏛️",
    "ESFJ": "🎀",
    "ISTP": "🛠️",
    "ISFP": "🎨",
    "ESTP": "🏄",
    "ESFP": "🎤",
}


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def parse_result_id(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, "测试结果不存在") from exc


def question_dict(question: PersonalityQuestion) -> dict[str, Any]:
    return {
        "id": str(question.id),
        "seq": question.seq,
        "question": question.question,
        "optionA": question.option_a,
        "optionB": question.option_b,
    }


def type_dict(profile: PersonalityType) -> dict[str, Any]:
    return {
        "code": profile.code,
        "name": profile.name,
        "emoji": TYPE_EMOJI.get(profile.code, "✨"),
        "summary": profile.summary,
        "description": profile.description,
        "traits": profile.traits,
        "strengths": profile.strengths,
        "growth": profile.growth,
        "workStyle": profile.work_style,
        "relations": profile.relations,
        "careers": profile.careers,
        "updatedAt": _dt(profile.updated_at),
    }


def _result_base_dict(result: PersonalityResult) -> dict[str, Any]:
    scores = result.scores if isinstance(result.scores, dict) else {}
    dimensions = scores.get("dimensions") if isinstance(scores, dict) else []
    return {
        "id": str(result.id),
        "typeCode": result.type_code,
        "dimensions": dimensions if isinstance(dimensions, list) else [],
        "completedAt": _dt(result.created_at),
        "durationSeconds": result.duration_seconds,
    }


async def get_questions(session: AsyncSession) -> dict[str, Any]:
    result = await session.execute(
        select(PersonalityQuestion).order_by(PersonalityQuestion.seq.asc())
    )
    questions = list(result.scalars().all())
    return {
        "total": len(questions),
        "list": [question_dict(item) for item in questions],
    }


def calculate_dimensions(
    questions: list[PersonalityQuestion], answers: dict[int, str]
) -> tuple[dict[str, dict[str, int]], list[dict[str, Any]], str]:
    counts: dict[str, dict[str, int]] = {
        meta["key"]: {meta["left"]: 0, meta["right"]: 0} for meta in DIMENSIONS
    }
    for question in questions:
        answer = answers[question.id]
        letter = question.a_letter if answer == "A" else question.b_letter
        bucket = counts.get(question.dimension)
        if bucket is not None and letter in bucket:
            bucket[letter] += 1

    dimensions: list[dict[str, Any]] = []
    type_code_parts: list[str] = []
    for meta in DIMENSIONS:
        left = meta["left"]
        right = meta["right"]
        bucket = counts[meta["key"]]
        left_count = bucket[left]
        right_count = bucket[right]
        total = left_count + right_count
        left_percent = round(left_count * 100 / total) if total else 0
        right_percent = 100 - left_percent if total else 0
        preferred = left if left_count > right_count else right
        preferred_percent = left_percent if preferred == left else right_percent
        if preferred_percent >= 70:
            strength = "明显"
        elif preferred_percent >= 58:
            strength = "较明显"
        else:
            strength = "轻微"
        type_code_parts.append(preferred)
        dimensions.append(
            {
                "key": meta["key"],
                "left": left,
                "leftName": meta["leftName"],
                "right": right,
                "rightName": meta["rightName"],
                "leftCount": left_count,
                "rightCount": right_count,
                "leftPercent": left_percent,
                "rightPercent": right_percent,
                "preferred": preferred,
                "preferredPercent": preferred_percent,
                "total": total,
                "strength": strength,
            }
        )
    return counts, dimensions, "".join(type_code_parts)


async def submit_test(
    session: AsyncSession, user: User, payload: PersonalitySubmitRequest
) -> dict[str, Any]:
    questions = list(
        (
            await session.execute(
                select(PersonalityQuestion).order_by(PersonalityQuestion.seq.asc())
            )
        )
        .scalars()
        .all()
    )
    if not questions:
        raise AppError(50000, "性格测试题库未配置")

    answers: dict[int, str] = {}
    for item in payload.answers:
        if item.questionId in answers:
            raise AppError(40003, "题目答案重复提交")
        answers[item.questionId] = item.answer

    question_ids = {question.id for question in questions}
    if set(answers.keys()) != question_ids:
        raise AppError(40003, f"请完成全部 {len(questions)} 道题目后再提交")

    counts, dimensions, type_code = calculate_dimensions(questions, answers)
    profile = (
        await session.execute(
            select(PersonalityType).where(PersonalityType.code == type_code)
        )
    ).scalar_one_or_none()
    if profile is None:
        raise AppError(50000, "性格测试结果配置不存在")

    ordered_answers = [
        {"questionId": question.id, "answer": answers[question.id]}
        for question in questions
    ]
    result = PersonalityResult(
        id=next_id(),
        user_id=user.id,
        type_code=type_code,
        scores={"counts": counts, "dimensions": dimensions},
        answers=ordered_answers,
        duration_seconds=payload.durationSeconds,
    )
    session.add(result)
    await session.commit()
    await session.refresh(result)
    data = _result_base_dict(result)
    data.update(
        {
            "typeName": profile.name,
            "typeEmoji": TYPE_EMOJI.get(profile.code, "✨"),
            "summary": profile.summary,
            "description": profile.description,
            "traits": profile.traits,
            "strengths": profile.strengths,
            "growth": profile.growth,
            "workStyle": profile.work_style,
            "relations": profile.relations,
            "careers": profile.careers,
        }
    )
    return data


async def list_my_results(
    session: AsyncSession, user: User, *, page: int, page_size: int
) -> dict[str, Any]:
    filters = [PersonalityResult.user_id == user.id]
    total = await session.scalar(
        select(func.count()).select_from(PersonalityResult).where(*filters)
    )
    rows = await session.execute(
        select(PersonalityResult, PersonalityType)
        .join(PersonalityType, PersonalityType.code == PersonalityResult.type_code)
        .where(*filters)
        .order_by(PersonalityResult.created_at.desc(), PersonalityResult.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = []
    for result, profile in rows.all():
        base = _result_base_dict(result)
        items.append(
            {
                "id": base["id"],
                "typeCode": result.type_code,
                "typeName": profile.name,
                "typeEmoji": TYPE_EMOJI.get(profile.code, "✨"),
                "summary": profile.summary,
                "durationSeconds": result.duration_seconds,
                "completedAt": base["completedAt"],
            }
        )
    return {
        "list": items,
        "page": page,
        "pageSize": page_size,
        "total": int(total or 0),
    }


async def get_my_result(
    session: AsyncSession, user: User, result_id: int
) -> dict[str, Any]:
    row = (
        await session.execute(
            select(PersonalityResult, PersonalityType)
            .join(PersonalityType, PersonalityType.code == PersonalityResult.type_code)
            .where(
                PersonalityResult.id == result_id,
                PersonalityResult.user_id == user.id,
            )
        )
    ).first()
    if row is None:
        raise AppError(40401, "测试结果不存在")
    result, profile = row
    data = _result_base_dict(result)
    data.update(
        {
            "typeName": profile.name,
            "typeEmoji": TYPE_EMOJI.get(profile.code, "✨"),
            "summary": profile.summary,
            "description": profile.description,
            "traits": profile.traits,
            "strengths": profile.strengths,
            "growth": profile.growth,
            "workStyle": profile.work_style,
            "relations": profile.relations,
            "careers": profile.careers,
        }
    )
    return data


async def list_admin_records(
    session: AsyncSession,
    *,
    page: int,
    page_size: int,
    keyword: str | None = None,
    type_code: str | None = None,
) -> dict[str, Any]:
    total_results = int(
        await session.scalar(select(func.count()).select_from(PersonalityResult)) or 0
    )
    total_users = int(
        await session.scalar(
            select(func.count(func.distinct(PersonalityResult.user_id)))
        )
        or 0
    )
    dist_rows = await session.execute(
        select(
            PersonalityResult.type_code,
            PersonalityType.name,
            func.count(),
        )
        .join(PersonalityType, PersonalityType.code == PersonalityResult.type_code)
        .group_by(PersonalityResult.type_code, PersonalityType.name)
        .order_by(func.count().desc())
    )
    distribution = [
        {
            "typeCode": code,
            "typeName": name,
            "emoji": TYPE_EMOJI.get(code, "✨"),
            "count": int(count),
        }
        for code, name, count in dist_rows.all()
    ]

    filters = []
    if keyword and keyword.strip():
        token = f"%{keyword.strip()}%"
        filters.append(
            or_(
                User.nickname.like(token),
                User.real_name.like(token),
                User.phone.like(token),
            )
        )
    if type_code and type_code.strip():
        filters.append(PersonalityResult.type_code == type_code.strip().upper())

    total = await session.scalar(
        select(func.count())
        .select_from(PersonalityResult)
        .join(User, User.id == PersonalityResult.user_id)
        .where(*filters)
    )
    rows = await session.execute(
        select(PersonalityResult, PersonalityType, User)
        .join(PersonalityType, PersonalityType.code == PersonalityResult.type_code)
        .join(User, User.id == PersonalityResult.user_id)
        .where(*filters)
        .order_by(PersonalityResult.created_at.desc(), PersonalityResult.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = []
    for result, profile, user in rows.all():
        base = _result_base_dict(result)
        items.append(
            {
                "id": base["id"],
                "userId": str(user.id),
                "nickname": user.nickname or "微信用户",
                "realName": user.real_name,
                "phone": user.phone,
                "typeCode": result.type_code,
                "typeName": profile.name,
                "typeEmoji": TYPE_EMOJI.get(profile.code, "✨"),
                "summary": profile.summary,
                "durationSeconds": result.duration_seconds,
                "completedAt": base["completedAt"],
            }
        )
    return {
        "list": items,
        "page": page,
        "pageSize": page_size,
        "total": int(total or 0),
        "stats": {
            "totalResults": total_results,
            "totalUsers": total_users,
            "distribution": distribution,
            "topType": distribution[0] if distribution else None,
        },
    }


async def get_admin_record(session: AsyncSession, result_id: int) -> dict[str, Any]:
    row = (
        await session.execute(
            select(PersonalityResult, PersonalityType, User)
            .join(PersonalityType, PersonalityType.code == PersonalityResult.type_code)
            .join(User, User.id == PersonalityResult.user_id)
            .where(PersonalityResult.id == result_id)
        )
    ).first()
    if row is None:
        raise AppError(40401, "测试记录不存在")
    result, profile, user = row
    base = _result_base_dict(result)
    base.update(
        {
            "typeName": profile.name,
            "typeEmoji": TYPE_EMOJI.get(profile.code, "✨"),
            "summary": profile.summary,
            "description": profile.description,
            "traits": profile.traits,
            "strengths": profile.strengths,
            "growth": profile.growth,
            "workStyle": profile.work_style,
            "relations": profile.relations,
            "careers": profile.careers,
        }
    )

    questions = {
        question.id: question
        for question in (
            await session.execute(select(PersonalityQuestion))
        )
        .scalars()
        .all()
    }
    answers = []
    raw_answers = result.answers if isinstance(result.answers, list) else []
    for item in raw_answers:
        if not isinstance(item, dict):
            continue
        question = questions.get(item.get("questionId"))
        answer = item.get("answer")
        if question is None:
            continue
        answers.append(
            {
                "questionId": str(question.id),
                "seq": question.seq,
                "question": question.question,
                "answer": answer,
                "answerText": question.option_a if answer == "A" else question.option_b,
                "dimension": question.dimension,
            }
        )
    answers.sort(key=lambda item: item["seq"])
    return {
        "record": {
            "id": base["id"],
            "userId": str(user.id),
            "nickname": user.nickname or "微信用户",
            "realName": user.real_name,
            "phone": user.phone,
            "typeCode": result.type_code,
            "typeName": profile.name,
            "completedAt": base["completedAt"],
            "durationSeconds": result.duration_seconds,
        },
        "result": base,
        "answers": answers,
    }


async def list_admin_questions(session: AsyncSession) -> dict[str, Any]:
    return await get_questions(session)


async def list_admin_types(session: AsyncSession) -> dict[str, Any]:
    rows = await session.execute(
        select(PersonalityType).order_by(PersonalityType.code.asc())
    )
    return {"list": [type_dict(item) for item in rows.scalars().all()]}


async def update_admin_type(
    session: AsyncSession,
    code: str,
    payload: PersonalityTypeUpdateRequest,
) -> dict[str, Any]:
    profile = (
        await session.execute(
            select(PersonalityType).where(PersonalityType.code == code.upper())
        )
    ).scalar_one_or_none()
    if profile is None:
        raise AppError(40401, "人格类型不存在")
    name = payload.name.strip()
    if not name:
        raise AppError(40003, "请输入类型名称")
    profile.name = name
    profile.summary = (payload.summary or "").strip() or None
    profile.description = (payload.description or "").strip() or None
    profile.traits = (payload.traits or "").strip() or None
    profile.strengths = (payload.strengths or "").strip() or None
    profile.growth = (payload.growth or "").strip() or None
    profile.work_style = (payload.workStyle or "").strip() or None
    profile.relations = (payload.relations or "").strip() or None
    profile.careers = (payload.careers or "").strip() or None
    await session.commit()
    await session.refresh(profile)
    return type_dict(profile)
