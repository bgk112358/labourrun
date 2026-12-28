from datetime import datetime
from typing import Any

from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import AppError
from app.models import Survey, SurveyAnswer, SurveyResponse, User
from app.schemas.c_end_survey import SurveySubmitRequest
from app.services.surveys import (
    CHOICE_TYPES,
    MAX_TEXT_LENGTH,
    MAX_TEXTAREA_LENGTH,
    _dt,
    _option_list,
    _question_dict,
    fill_state,
)
from app.utils.snowflake import next_id


async def _load_survey(
    session: AsyncSession, survey_id: int, *, lock: bool = False
) -> Survey:
    stmt = (
        select(Survey)
        .options(selectinload(Survey.questions))
        .where(Survey.id == survey_id)
        .execution_options(populate_existing=True)
    )
    if lock:
        stmt = stmt.with_for_update()
    survey = (await session.execute(stmt)).scalar_one_or_none()
    if survey is None:
        raise AppError(40401, "问卷不存在或未发布")
    return survey


def _user_respondent_key(user_id: int) -> str:
    return f"u:{user_id}"


async def list_published_surveys(
    session: AsyncSession,
    user: User | None,
    *,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    base_filters = [Survey.status == "published"]
    total = await session.scalar(
        select(func.count()).select_from(Survey).where(*base_filters)
    )
    result = await session.execute(
        select(Survey)
        .options(selectinload(Survey.questions))
        .where(*base_filters)
        .order_by(Survey.created_at.desc(), Survey.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    surveys = list(result.scalars().all())
    survey_ids = [item.id for item in surveys]
    submitted_map: dict[int, datetime | None] = {}
    if user is not None and survey_ids:
        rows = await session.execute(
            select(SurveyResponse.survey_id, SurveyResponse.submitted_at).where(
                SurveyResponse.survey_id.in_(survey_ids),
                or_(
                    SurveyResponse.respondent_key == _user_respondent_key(user.id),
                    SurveyResponse.user_id == user.id,
                ),
            )
        )
        submitted_map = {int(survey_id): submitted_at for survey_id, submitted_at in rows.all()}
    now = datetime.now()
    items = []
    for survey in surveys:
        state = fill_state(survey, now)
        submitted = survey.id in submitted_map
        items.append(
            {
                "id": str(survey.id),
                "title": survey.title,
                "description": survey.description,
                "status": survey.status,
                "fillState": state,
                "requireLogin": bool(survey.require_login),
                "limitOnePerUser": bool(survey.limit_one_per_user),
                "startAt": _dt(survey.start_at),
                "endAt": _dt(survey.end_at),
                "questionCount": len(survey.questions),
                "mySubmitted": submitted,
                "submittedAt": _dt(submitted_map.get(survey.id)),
                "canSubmit": state == "open"
                and not (survey.limit_one_per_user and submitted),
            }
        )
    return {
        "list": items,
        "page": page,
        "pageSize": page_size,
        "total": int(total or 0),
    }


async def list_my_surveys(
    session: AsyncSession,
    user: User,
    *,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    if page < 1 or page_size < 1 or page_size > 50:
        raise AppError(40003, "分页参数不合法")
    rows = await session.execute(
        select(SurveyResponse.survey_id, Survey.title)
        .join(Survey, Survey.id == SurveyResponse.survey_id)
        .where(
            or_(
                SurveyResponse.user_id == user.id,
                SurveyResponse.respondent_key == _user_respondent_key(user.id),
            )
        )
        .order_by(SurveyResponse.submitted_at.desc(), SurveyResponse.id.desc())
    )
    seen: set[int] = set()
    items: list[dict[str, Any]] = []
    for survey_id, title in rows.all():
        if survey_id in seen:
            continue
        seen.add(survey_id)
        items.append({"id": str(survey_id), "title": title})
    total = len(items)
    start = (page - 1) * page_size
    return {
        "list": items[start : start + page_size],
        "page": page,
        "pageSize": page_size,
        "total": total,
    }


async def delete_my_survey(
    session: AsyncSession, survey_id: int, user: User
) -> dict[str, Any]:
    result = await session.execute(
        select(SurveyResponse.id).where(
            SurveyResponse.survey_id == survey_id,
            or_(
                SurveyResponse.user_id == user.id,
                SurveyResponse.respondent_key == _user_respondent_key(user.id),
            ),
        )
    )
    response_ids = list(result.scalars().all())
    if not response_ids:
        raise AppError(40401, "问卷记录不存在")
    await session.execute(
        delete(SurveyAnswer).where(SurveyAnswer.response_id.in_(response_ids))
    )
    await session.execute(
        delete(SurveyResponse).where(SurveyResponse.id.in_(response_ids))
    )
    await session.commit()
    return {"deleted": len(response_ids)}


async def get_published_survey(
    session: AsyncSession, survey_id: int, user: User | None
) -> dict[str, Any]:
    survey = await _load_survey(session, survey_id)
    if survey.status == "draft":
        raise AppError(40401, "问卷不存在或未发布")
    questions = sorted(survey.questions, key=lambda item: (item.sort_order, item.id))
    state = fill_state(survey)
    submitted_at: datetime | None = None
    if user is not None:
        submitted_at = await session.scalar(
            select(SurveyResponse.submitted_at).where(
                SurveyResponse.survey_id == survey.id,
                or_(
                    SurveyResponse.respondent_key == _user_respondent_key(user.id),
                    SurveyResponse.user_id == user.id,
                ),
            )
        )
    has_submitted = submitted_at is not None
    can_submit = state == "open" and not (survey.limit_one_per_user and has_submitted)
    return {
        "id": str(survey.id),
        "title": survey.title,
        "description": survey.description,
        "status": survey.status,
        "fillState": state,
        "requireLogin": bool(survey.require_login),
        "limitOnePerUser": bool(survey.limit_one_per_user),
        "startAt": _dt(survey.start_at),
        "endAt": _dt(survey.end_at),
        "publishedAt": _dt(survey.published_at),
        "questionCount": len(questions),
        "questions": [_question_dict(item) for item in questions],
        "hasSubmitted": has_submitted,
        "submittedAt": _dt(submitted_at),
        "canSubmit": can_submit,
    }


def _parse_question_id(value: str | int) -> int:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError) as exc:
        raise AppError(40003, "答案数据异常") from exc


async def submit_survey_answer(
    session: AsyncSession,
    survey_id: int,
    user: User | None,
    payload: SurveySubmitRequest,
    *,
    submit_ip: str | None = None,
    user_agent: str | None = None,
) -> dict[str, Any]:
    survey = await _load_survey(session, survey_id)
    if survey.status == "draft":
        raise AppError(40401, "问卷不存在或未发布")
    if survey.status == "closed":
        raise AppError(40003, "问卷已停止收集")
    now = datetime.now()
    if survey.start_at and now < survey.start_at:
        raise AppError(40003, "问卷尚未开始")
    if survey.end_at and now > survey.end_at:
        raise AppError(40003, "问卷已结束")
    if survey.require_login and user is None:
        raise AppError(40001, "请先登录后填写", http_status=401)
    if survey.limit_one_per_user:
        if user is None:
            raise AppError(40001, "请先登录后填写", http_status=401)
        respondent_key = _user_respondent_key(user.id)
        exists = await session.scalar(
            select(SurveyResponse.id).where(
                SurveyResponse.survey_id == survey.id,
                or_(
                    SurveyResponse.respondent_key == respondent_key,
                    SurveyResponse.user_id == user.id,
                ),
            )
        )
        if exists is not None:
            raise AppError(40003, "您已提交过该问卷")
    else:
        respondent_key = f"r:{next_id()}"

    questions = sorted(survey.questions, key=lambda item: (item.sort_order, item.id))
    question_map = {question.id: question for question in questions}
    answer_inputs: dict[int, Any] = {}
    for item in payload.answers:
        question_id = _parse_question_id(item.questionId)
        if question_id not in question_map:
            raise AppError(40003, "题目不存在或已失效")
        if question_id in answer_inputs:
            raise AppError(40003, "同一题目不能重复提交")
        answer_inputs[question_id] = item

    response_id = next_id()
    answers_to_add: list[SurveyAnswer] = []
    for index, question in enumerate(questions, start=1):
        item = answer_inputs.get(question.id)
        if question.question_type in CHOICE_TYPES:
            raw_keys = item.selectedKeys if item is not None else []
            keys: list[str] = []
            for raw_key in raw_keys or []:
                key = str(raw_key).strip()
                if key and key not in keys:
                    keys.append(key)
            option_keys = {
                option["key"] for option in _option_list(question)
            }
            if question.question_type == "single" and len(keys) > 1:
                raise AppError(40003, f"第 {index} 题为单选题，只能选择一个选项")
            for key in keys:
                if key not in option_keys:
                    raise AppError(40003, f"第 {index} 题选项不存在")
            if question.required and not keys:
                raise AppError(40003, f"请回答第 {index} 题")
            if keys:
                answers_to_add.append(
                    SurveyAnswer(
                        id=next_id(),
                        response_id=response_id,
                        question_id=question.id,
                        selected_keys=keys,
                    )
                )
        else:
            text = (item.text or "").strip() if item is not None else ""
            max_length = (
                MAX_TEXT_LENGTH
                if question.question_type == "text"
                else MAX_TEXTAREA_LENGTH
            )
            if len(text) > max_length:
                raise AppError(
                    40003, f"第 {index} 题回答不能超过 {max_length} 个字"
                )
            if question.required and not text:
                raise AppError(40003, f"请回答第 {index} 题")
            if text:
                answers_to_add.append(
                    SurveyAnswer(
                        id=next_id(),
                        response_id=response_id,
                        question_id=question.id,
                        answer_text=text,
                    )
                )

    response = SurveyResponse(
        id=response_id,
        survey_id=survey.id,
        user_id=user.id if user is not None else None,
        respondent_key=respondent_key,
        submitted_at=now,
        ip=(submit_ip or "")[:45] or None,
        user_agent=(user_agent or "")[:500] or None,
        created_at=now,
    )
    try:
        session.add(response)
        await session.flush()
        for answer in answers_to_add:
            session.add(answer)
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise AppError(40003, "您已提交过该问卷") from exc
    return {"responseId": str(response_id), "submittedAt": _dt(now)}
