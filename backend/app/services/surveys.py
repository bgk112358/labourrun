from collections import Counter
from datetime import datetime
from io import BytesIO
from typing import Any
from urllib.parse import quote

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import AppError
from app.models import (
    AdminUser,
    Survey,
    SurveyAnswer,
    SurveyQuestion,
    SurveyResponse,
    User,
)
from app.schemas.survey import SurveyCreateRequest, SurveyQuestionIn, SurveySaveRequest
from app.services.serializers import mask_phone
from app.utils.snowflake import next_id

SURVEY_STATUSES = {"draft", "published", "closed"}
QUESTION_TYPES = {"single", "multiple", "text", "textarea"}
CHOICE_TYPES = {"single", "multiple"}
MAX_TEXT_LENGTH = 500
MAX_TEXTAREA_LENGTH = 5000
QUESTION_TYPE_TEXT = {
    "single": "单选题",
    "multiple": "多选题",
    "text": "单行填空",
    "textarea": "多行文本",
}
EXPORT_TEXT_PREVIEW_LIMIT = 200


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _option_list(question: SurveyQuestion) -> list[dict[str, str]]:
    raw = question.options if isinstance(question.options, list) else []
    options: list[dict[str, str]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        key = str(item.get("key") or "").strip()
        label = str(item.get("label") or "").strip()
        if key and label:
            options.append({"key": key, "label": label})
    return options


def fill_state(survey: Survey, now: datetime | None = None) -> str:
    if survey.status == "draft":
        return "draft"
    if survey.status == "closed":
        return "closed"
    current = now or datetime.now()
    if survey.start_at and current < survey.start_at:
        return "not_started"
    if survey.end_at and current > survey.end_at:
        return "ended"
    return "open"


def _question_dict(question: SurveyQuestion) -> dict[str, Any]:
    options = _option_list(question) if question.question_type in CHOICE_TYPES else []
    return {
        "id": str(question.id),
        "questionType": question.question_type,
        "questionTypeText": QUESTION_TYPE_TEXT.get(question.question_type, question.question_type),
        "title": question.title,
        "description": question.description,
        "required": bool(question.required),
        "options": options or None,
        "sortOrder": question.sort_order,
    }


def _survey_base_dict(
    survey: Survey,
    question_count: int,
    response_count: int,
    now: datetime | None = None,
) -> dict[str, Any]:
    return {
        "id": str(survey.id),
        "title": survey.title,
        "description": survey.description,
        "status": survey.status,
        "fillState": fill_state(survey, now),
        "requireLogin": bool(survey.require_login),
        "limitOnePerUser": bool(survey.limit_one_per_user),
        "startAt": _dt(survey.start_at),
        "endAt": _dt(survey.end_at),
        "publishedAt": _dt(survey.published_at),
        "questionCount": question_count,
        "responseCount": response_count,
        "createdAt": _dt(survey.created_at),
        "updatedAt": _dt(survey.updated_at),
    }


def _survey_detail_dict(
    survey: Survey,
    response_count: int,
    now: datetime | None = None,
) -> dict[str, Any]:
    questions = sorted(survey.questions, key=lambda item: (item.sort_order, item.id))
    data = _survey_base_dict(survey, len(questions), response_count, now)
    data["questions"] = [_question_dict(item) for item in questions]
    # 基础信息、填写规则和起止时间始终允许修改；题目和选项仅在没有回收数据时允许修改
    data["canEdit"] = True
    data["canEditQuestions"] = response_count == 0
    return data


def _parse_id(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, "问卷不存在") from exc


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
        raise AppError(40401, "问卷不存在")
    return survey


async def _response_count(session: AsyncSession, survey_id: int) -> int:
    count = await session.scalar(
        select(func.count())
        .select_from(SurveyResponse)
        .where(SurveyResponse.survey_id == survey_id)
    )
    return int(count or 0)


def _normalize_questions(
    questions: list[SurveyQuestionIn],
) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    for index, item in enumerate(questions, start=1):
        title = item.title.strip()
        if not title:
            raise AppError(40003, f"第 {index} 题题目不能为空")
        description = item.description.strip() if item.description and item.description.strip() else None
        options: list[dict[str, str]] | None = None
        if item.questionType in CHOICE_TYPES:
            raw_options = item.options or []
            if len(raw_options) < 2:
                raise AppError(40003, f"第 {index} 题至少需要 2 个选项")
            if len(raw_options) > 26:
                raise AppError(40003, f"第 {index} 题最多支持 26 个选项")
            cleaned: list[dict[str, str]] = []
            for option in raw_options:
                label = option.label.strip()
                if not label:
                    raise AppError(40003, f"第 {index} 题选项内容不能为空")
                cleaned.append(
                    {"key": chr(ord("A") + len(cleaned)), "label": label}
                )
            options = cleaned
        normalized.append(
            {
                "questionType": item.questionType,
                "title": title,
                "description": description,
                "required": bool(item.required),
                "options": options,
            }
        )
    return normalized


def _validate_save_payload(payload: SurveySaveRequest) -> dict[str, Any]:
    title = payload.title.strip()
    if not title:
        raise AppError(40003, "请输入问卷标题")
    description = payload.description.strip() if payload.description and payload.description.strip() else None
    if payload.limitOnePerUser and not payload.requireLogin:
        raise AppError(40003, "开启每人限填 1 次时，需要同时开启登录后填写")
    if payload.startAt and payload.endAt and payload.startAt >= payload.endAt:
        raise AppError(40003, "问卷开始时间必须早于结束时间")
    return {
        "title": title,
        "description": description,
        "require_login": int(payload.requireLogin),
        "limit_one_per_user": int(payload.limitOnePerUser),
        "start_at": payload.startAt,
        "end_at": payload.endAt,
        "questions": _normalize_questions(payload.questions),
    }


FILL_STATES = {"draft", "not_started", "open", "ended", "closed"}


def _state_filters(state: str, now: datetime) -> list[Any]:
    if state == "draft":
        return [Survey.status == "draft"]
    if state == "closed":
        return [Survey.status == "closed"]
    if state == "published":
        return [Survey.status == "published"]
    if state == "not_started":
        return [
            Survey.status == "published",
            Survey.start_at.is_not(None),
            Survey.start_at > now,
        ]
    if state == "ended":
        return [
            Survey.status == "published",
            Survey.end_at.is_not(None),
            Survey.end_at < now,
        ]
    if state == "open":
        return [
            Survey.status == "published",
            or_(Survey.start_at.is_(None), Survey.start_at <= now),
            or_(Survey.end_at.is_(None), Survey.end_at >= now),
        ]
    raise AppError(40003, "问卷状态参数不合法")


async def list_surveys(
    session: AsyncSession,
    admin: AdminUser,
    *,
    page: int,
    page_size: int,
    keyword: str | None = None,
    status: str | None = None,
) -> dict[str, Any]:
    now = datetime.now()
    filters = []
    if keyword and keyword.strip():
        token = f"%{keyword.strip()}%"
        filters.append(or_(Survey.title.like(token), Survey.description.like(token)))
    if status and status != "all":
        if status not in FILL_STATES and status != "published":
            raise AppError(40003, "问卷状态参数不合法")
        filters.extend(_state_filters(status, now))
    total = await session.scalar(
        select(func.count()).select_from(Survey).where(*filters)
    )
    result = await session.execute(
        select(Survey)
        .options(selectinload(Survey.questions))
        .where(*filters)
        .order_by(Survey.created_at.desc(), Survey.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    surveys = list(result.scalars().all())
    survey_ids = [item.id for item in surveys]
    counts: dict[int, int] = {}
    if survey_ids:
        rows = await session.execute(
            select(SurveyResponse.survey_id, func.count())
            .where(SurveyResponse.survey_id.in_(survey_ids))
            .group_by(SurveyResponse.survey_id)
        )
        counts = {int(survey_id): int(count) for survey_id, count in rows.all()}
    return {
        "list": [
            _survey_base_dict(
                item,
                len(item.questions),
                counts.get(item.id, 0),
                now,
            )
            for item in surveys
        ],
        "page": page,
        "pageSize": page_size,
        "total": int(total or 0),
    }


async def get_survey_detail(session: AsyncSession, survey_id: int) -> dict[str, Any]:
    survey = await _load_survey(session, survey_id)
    responses = await _response_count(session, survey_id)
    return _survey_detail_dict(survey, responses)


async def create_survey(
    session: AsyncSession, admin: AdminUser, payload: SurveyCreateRequest
) -> dict[str, Any]:
    title = payload.title.strip()
    if not title:
        raise AppError(40003, "请输入问卷标题")
    now = datetime.now()
    survey = Survey(
        id=next_id(),
        title=title,
        description=None,
        status="draft",
        require_login=0,
        limit_one_per_user=0,
        created_by=admin.id,
        updated_by=admin.id,
        created_at=now,
        updated_at=now,
    )
    session.add(survey)
    await session.commit()
    return await get_survey_detail(session, survey.id)


async def save_survey(
    session: AsyncSession,
    admin: AdminUser,
    survey_id: int,
    payload: SurveySaveRequest,
) -> dict[str, Any]:
    survey = await _load_survey(session, survey_id)
    responses = await _response_count(session, survey_id)
    data = _validate_save_payload(payload)
    if responses > 0 and data["questions"]:
        existing_questions = sorted(
            survey.questions, key=lambda item: (item.sort_order, item.id)
        )
        existing_signature = [
            {
                "questionType": item.question_type,
                "title": item.title,
                "description": item.description,
                "required": bool(item.required),
                "options": _option_list(item)
                if item.question_type in CHOICE_TYPES
                else None,
            }
            for item in existing_questions
        ]
        if existing_signature != data["questions"]:
            raise AppError(40003, "问卷已有回收数据，题目和选项不可修改")
    now = datetime.now()
    survey.title = data["title"]
    survey.description = data["description"]
    survey.require_login = data["require_login"]
    survey.limit_one_per_user = data["limit_one_per_user"]
    survey.start_at = data["start_at"]
    survey.end_at = data["end_at"]
    survey.updated_by = admin.id
    survey.updated_at = now
    if responses == 0:
        await session.execute(
            delete(SurveyQuestion).where(SurveyQuestion.survey_id == survey_id)
        )
        for index, item in enumerate(data["questions"]):
            session.add(
                SurveyQuestion(
                    id=next_id(),
                    survey_id=survey_id,
                    question_type=item["questionType"],
                    title=item["title"],
                    description=item["description"],
                    required=int(item["required"]),
                    options=item["options"],
                    sort_order=index,
                    created_at=now,
                    updated_at=now,
                )
            )
    await session.commit()
    if responses == 0:
        session.expire_all()
    return await get_survey_detail(session, survey_id)


async def publish_survey(
    session: AsyncSession, admin: AdminUser, survey_id: int
) -> dict[str, Any]:
    survey = await _load_survey(session, survey_id)
    if not survey.questions:
        raise AppError(40003, "请先添加至少 1 道题目后再发布")
    now = datetime.now()
    if survey.start_at and survey.end_at and survey.start_at >= survey.end_at:
        raise AppError(40003, "问卷开始时间必须早于结束时间")
    if survey.end_at and survey.end_at <= now:
        raise AppError(40003, "问卷结束时间已过，请先修改结束时间后再发布")
    survey.status = "published"
    if survey.published_at is None:
        survey.published_at = now
    survey.updated_by = admin.id
    survey.updated_at = now
    await session.commit()
    return await get_survey_detail(session, survey_id)


async def close_survey(
    session: AsyncSession, admin: AdminUser, survey_id: int
) -> dict[str, Any]:
    survey = await _load_survey(session, survey_id)
    if survey.status == "draft":
        raise AppError(40003, "草稿问卷尚未发布，无需停止")
    now = datetime.now()
    survey.status = "closed"
    survey.updated_by = admin.id
    survey.updated_at = now
    await session.commit()
    return await get_survey_detail(session, survey_id)


async def delete_survey(session: AsyncSession, survey_id: int) -> None:
    survey = await _load_survey(session, survey_id)
    responses = await _response_count(session, survey_id)
    if responses > 0:
        raise AppError(40003, "问卷已有回收数据，不能删除")
    await session.delete(survey)
    await session.commit()


async def duplicate_survey(
    session: AsyncSession, admin: AdminUser, survey_id: int
) -> dict[str, Any]:
    source = await _load_survey(session, survey_id)
    now = datetime.now()
    title = f"{source.title}（副本）"
    if len(title) > 100:
        title = source.title[:96] + "（副本）"
    copy_survey = Survey(
        id=next_id(),
        title=title,
        description=source.description,
        status="draft",
        require_login=source.require_login,
        limit_one_per_user=source.limit_one_per_user,
        start_at=source.start_at,
        end_at=source.end_at,
        created_by=admin.id,
        updated_by=admin.id,
        published_at=None,
        created_at=now,
        updated_at=now,
    )
    session.add(copy_survey)
    await session.flush()
    for question in sorted(source.questions, key=lambda item: (item.sort_order, item.id)):
        session.add(
            SurveyQuestion(
                id=next_id(),
                survey_id=copy_survey.id,
                question_type=question.question_type,
                title=question.title,
                description=question.description,
                required=question.required,
                options=question.options,
                sort_order=question.sort_order,
                created_at=now,
                updated_at=now,
            )
        )
    await session.commit()
    return await get_survey_detail(session, copy_survey.id)


async def get_survey_stats(
    session: AsyncSession, survey_id: int
) -> dict[str, Any]:
    survey = await _load_survey(session, survey_id)
    questions = sorted(survey.questions, key=lambda item: (item.sort_order, item.id))
    total = await _response_count(session, survey_id)
    rows = []
    if questions:
        result = await session.execute(
            select(SurveyAnswer, SurveyResponse.submitted_at)
            .join(SurveyResponse, SurveyResponse.id == SurveyAnswer.response_id)
            .where(SurveyResponse.survey_id == survey_id)
            .order_by(SurveyResponse.submitted_at.desc(), SurveyAnswer.id.desc())
        )
        rows = list(result.all())
    answers_by_question: dict[int, list[tuple[SurveyAnswer, datetime | None]]] = {
        question.id: [] for question in questions
    }
    for answer, submitted_at in rows:
        answers_by_question.setdefault(answer.question_id, []).append(
            (answer, submitted_at)
        )

    question_stats: list[dict[str, Any]] = []
    for question in questions:
        q_answers = answers_by_question.get(question.id, [])
        data = _question_dict(question)
        if question.question_type in CHOICE_TYPES:
            counts: Counter[str] = Counter()
            answered = 0
            for answer, _ in q_answers:
                keys = answer.selected_keys if isinstance(answer.selected_keys, list) else []
                valid_keys: list[str] = []
                for key in keys:
                    text = str(key)
                    if text and text not in valid_keys:
                        valid_keys.append(text)
                if valid_keys:
                    answered += 1
                    for key in valid_keys:
                        counts[key] += 1
            option_map = {item["key"]: item for item in _option_list(question)}
            options_payload = []
            for item in _option_list(question):
                count = counts.get(item["key"], 0)
                options_payload.append(
                    {
                        "key": item["key"],
                        "label": item["label"],
                        "count": count,
                        "percent": round(count * 100 / total, 1) if total else 0.0,
                    }
                )
            # 防御历史数据中出现已删除选项的情况
            for key, count in counts.items():
                if key not in option_map:
                    options_payload.append(
                        {
                            "key": key,
                            "label": key,
                            "count": count,
                            "percent": round(count * 100 / total, 1) if total else 0.0,
                        }
                    )
            data["options"] = options_payload
            data["answeredCount"] = answered
        else:
            texts: list[dict[str, Any]] = []
            for answer, submitted_at in q_answers:
                text = (answer.answer_text or "").strip()
                if not text:
                    continue
                texts.append(
                    {
                        "responseId": str(answer.response_id),
                        "text": text,
                        "submittedAt": _dt(submitted_at),
                    }
                )
            data["answeredCount"] = len(texts)
            data["textCount"] = len(texts)
            data["textAnswers"] = texts[:EXPORT_TEXT_PREVIEW_LIMIT]
        question_stats.append(data)

    return {
        "survey": _survey_base_dict(survey, len(questions), total),
        "responseCount": total,
        "questionCount": len(questions),
        "questions": question_stats,
    }


async def _load_response_rows(
    session: AsyncSession,
    survey: Survey,
) -> tuple[list[SurveyResponse], dict[int, User], dict[int, dict[int, SurveyAnswer]]]:
    result = await session.execute(
        select(SurveyResponse)
        .where(SurveyResponse.survey_id == survey.id)
        .order_by(SurveyResponse.submitted_at.desc(), SurveyResponse.id.desc())
    )
    responses = list(result.scalars().all())
    response_ids = [item.id for item in responses]
    user_ids = sorted({item.user_id for item in responses if item.user_id is not None})
    users: dict[int, User] = {}
    if user_ids:
        user_rows = await session.execute(select(User).where(User.id.in_(user_ids)))
        users = {int(item.id): item for item in user_rows.scalars().all()}
    answers_map: dict[int, dict[int, SurveyAnswer]] = {}
    if response_ids:
        answer_rows = await session.execute(
            select(SurveyAnswer).where(SurveyAnswer.response_id.in_(response_ids))
        )
        for answer in answer_rows.scalars().all():
            answers_map.setdefault(answer.response_id, {})[answer.question_id] = answer
    return responses, users, answers_map


def _response_dict(
    response: SurveyResponse,
    user: User | None,
    questions: list[SurveyQuestion],
    answer_map: dict[int, SurveyAnswer],
) -> dict[str, Any]:
    answers = []
    for question in questions:
        answer = answer_map.get(question.id)
        selected_keys: list[str] = []
        text: str | None = None
        if answer is not None:
            if isinstance(answer.selected_keys, list):
                selected_keys = [str(key) for key in answer.selected_keys if str(key)]
            text = answer.answer_text
        option_labels = {item["key"]: item["label"] for item in _option_list(question)}
        answers.append(
            {
                "questionId": str(question.id),
                "questionTitle": question.title,
                "questionType": question.question_type,
                "selectedKeys": selected_keys,
                "selectedLabels": [
                    option_labels.get(key, key) for key in selected_keys
                ],
                "text": text,
            }
        )
    if user is not None:
        respondent_name = user.real_name or user.nickname or "微信用户"
        phone_masked = mask_phone(user.phone)
        is_anonymous = False
    else:
        respondent_name = "匿名用户"
        phone_masked = None
        is_anonymous = True
    return {
        "id": str(response.id),
        "submittedAt": _dt(response.submitted_at),
        "respondentName": respondent_name,
        "isAnonymous": is_anonymous,
        "phoneMasked": phone_masked,
        "answers": answers,
    }


async def list_survey_responses(
    session: AsyncSession,
    survey_id: int,
    *,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    survey = await _load_survey(session, survey_id)
    questions = sorted(survey.questions, key=lambda item: (item.sort_order, item.id))
    total = await _response_count(session, survey_id)
    result = await session.execute(
        select(SurveyResponse)
        .where(SurveyResponse.survey_id == survey_id)
        .order_by(SurveyResponse.submitted_at.desc(), SurveyResponse.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    responses = list(result.scalars().all())
    user_ids = sorted({item.user_id for item in responses if item.user_id is not None})
    users: dict[int, User] = {}
    if user_ids:
        user_rows = await session.execute(select(User).where(User.id.in_(user_ids)))
        users = {int(item.id): item for item in user_rows.scalars().all()}
    answers_map: dict[int, dict[int, SurveyAnswer]] = {}
    response_ids = [item.id for item in responses]
    if response_ids:
        answer_rows = await session.execute(
            select(SurveyAnswer).where(SurveyAnswer.response_id.in_(response_ids))
        )
        for answer in answer_rows.scalars().all():
            answers_map.setdefault(answer.response_id, {})[answer.question_id] = answer
    return {
        "list": [
            _response_dict(
                item,
                users.get(item.user_id) if item.user_id is not None else None,
                questions,
                answers_map.get(item.id, {}),
            )
            for item in responses
        ],
        "page": page,
        "pageSize": page_size,
        "total": total,
        "questions": [_question_dict(item) for item in questions],
    }


def _answer_display_text(question: SurveyQuestion, answer: SurveyAnswer | None) -> str:
    if answer is None:
        return ""
    if question.question_type in CHOICE_TYPES:
        keys = answer.selected_keys if isinstance(answer.selected_keys, list) else []
        label_map = {item["key"]: item["label"] for item in _option_list(question)}
        return "、".join(label_map.get(str(key), str(key)) for key in keys)
    return answer.answer_text or ""


def content_disposition(filename: str) -> str:
    fallback = "survey-responses.xlsx"
    return (
        f'attachment; filename="{fallback}"; '
        f"filename*=UTF-8''{quote(filename)}"
    )


async def export_survey_responses(
    session: AsyncSession, survey_id: int
) -> tuple[bytes, str]:
    survey = await _load_survey(session, survey_id)
    questions = sorted(survey.questions, key=lambda item: (item.sort_order, item.id))
    responses, users, answers_map = await _load_response_rows(session, survey)
    responses.reverse()  # 导出按提交时间正序

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "问卷回答"
    headers = ["序号", "提交时间", "填写人"] + [
        f"{index + 1}. {question.title}"
        for index, question in enumerate(questions)
    ]
    sheet.append(headers)

    thin = Side(style="thin", color="D9E2EC")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    header_fill = PatternFill("solid", fgColor="EAF3FF")
    header_font = Font(bold=True, color="1F2D3D")
    for cell in sheet[1]:
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
    sheet.freeze_panes = "A2"

    for index, response in enumerate(responses, start=1):
        user = users.get(response.user_id) if response.user_id is not None else None
        respondent_name = (
            (user.real_name or user.nickname or "微信用户") if user else "匿名用户"
        )
        answer_map = answers_map.get(response.id, {})
        row = [
            index,
            response.submitted_at.strftime("%Y-%m-%d %H:%M:%S")
            if response.submitted_at
            else "",
            respondent_name,
        ]
        for question in questions:
            row.append(_answer_display_text(question, answer_map.get(question.id)))
        sheet.append(row)

    for row_cells in sheet.iter_rows(min_row=2):
        for cell in row_cells:
            cell.border = border
            cell.alignment = Alignment(vertical="top", wrap_text=True)

    widths = [8, 20, 16] + [24 for _ in questions]
    for col_index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(col_index)].width = width

    buffer = BytesIO()
    workbook.save(buffer)
    safe_title = survey.title.replace("/", "_").replace("\\", "_")
    filename = f"问卷_{safe_title}_{datetime.now():%Y%m%d%H%M%S}.xlsx"
    return buffer.getvalue(), filename


def parse_survey_id(value: str) -> int:
    return _parse_id(value)
