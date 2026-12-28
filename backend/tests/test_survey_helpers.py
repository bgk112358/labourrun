from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.core.exceptions import AppError
from app.schemas.c_end_survey import SurveySubmitRequest
from app.schemas.survey import SurveyQuestionIn, SurveySaveRequest
from app.services.surveys import _normalize_questions, fill_state


def test_survey_schema_accepts_basic_question_types() -> None:
    payload = SurveySaveRequest(
        title="满意度调查",
        description="请如实填写",
        requireLogin=True,
        limitOnePerUser=True,
        questions=[
            SurveyQuestionIn(
                questionType="single",
                title="总体满意度",
                required=True,
                options=[{"label": "满意"}, {"label": "一般"}],
            ),
            SurveyQuestionIn(
                questionType="multiple",
                title="喜欢的环节",
                options=[{"label": "讲座"}, {"label": "手工"}],
            ),
            SurveyQuestionIn(questionType="text", title="姓名"),
            SurveyQuestionIn(questionType="textarea", title="意见建议"),
        ],
    )
    assert len(payload.questions) == 4
    assert payload.questions[0].options is not None
    assert payload.questions[0].options[0].label == "满意"


def test_survey_question_rejects_unknown_type() -> None:
    with pytest.raises(ValidationError):
        SurveyQuestionIn(questionType="rating", title="评分")  # type: ignore[arg-type]


def test_normalize_questions_assigns_option_keys_and_cleans_text() -> None:
    questions = [
        SurveyQuestionIn(
            questionType="single",
            title="  题目一  ",
            required=True,
            options=[{"label": " 选项一 "}, {"label": "选项二"}],
        ),
        SurveyQuestionIn(
            questionType="multiple",
            title="题目二",
            options=[{"label": "A"}, {"label": "B"}, {"label": "C"}],
        ),
        SurveyQuestionIn(
            questionType="text",
            title="题目三",
            description="  说明  ",
            options=[{"label": "会被忽略"}],
        ),
    ]
    normalized = _normalize_questions(questions)
    assert normalized[0]["title"] == "题目一"
    assert normalized[0]["options"] == [
        {"key": "A", "label": "选项一"},
        {"key": "B", "label": "选项二"},
    ]
    assert [item["key"] for item in normalized[1]["options"]] == ["A", "B", "C"]
    assert normalized[2]["options"] is None
    assert normalized[2]["description"] == "说明"


def test_normalize_questions_requires_two_options_for_choice() -> None:
    with pytest.raises(AppError):
        _normalize_questions(
            [
                SurveyQuestionIn(
                    questionType="single",
                    title="单选题",
                    options=[{"label": "唯一选项"}],
                )
            ]
        )


def test_fill_state_boundaries() -> None:
    now = datetime(2026, 12, 23, 12, 0, 0)
    base = {"start_at": None, "end_at": None}

    def survey(**kwargs):
        return SimpleNamespace(**base, **kwargs)

    assert fill_state(survey(status="draft"), now) == "draft"
    assert fill_state(survey(status="closed"), now) == "closed"
    assert fill_state(survey(status="published"), now) == "open"
    assert (
        fill_state(
            survey(status="published", start_at=now + timedelta(hours=1)), now
        )
        == "not_started"
    )
    assert (
        fill_state(
            survey(status="published", end_at=now - timedelta(hours=1)), now
        )
        == "ended"
    )
    assert (
        fill_state(
            survey(
                status="published",
                start_at=now - timedelta(hours=1),
                end_at=now + timedelta(hours=1),
            ),
            now,
        )
        == "open"
    )


def test_submit_schema_accepts_choice_and_text_answers() -> None:
    payload = SurveySubmitRequest(
        answers=[
            {"questionId": "1", "selectedKeys": ["A"]},
            {"questionId": 2, "selectedKeys": ["A", "C"]},
            {"questionId": "3", "text": "很好"},
        ]
    )
    assert len(payload.answers) == 3
    assert payload.answers[1].questionId == 2
