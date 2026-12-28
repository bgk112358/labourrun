from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

QuestionType = Literal["single", "multiple", "text", "textarea"]


class SurveyOptionIn(BaseModel):
    key: str | None = Field(default=None, max_length=10)
    label: str = Field(min_length=1, max_length=200)


class SurveyQuestionIn(BaseModel):
    questionType: QuestionType
    title: str = Field(min_length=1, max_length=500)
    description: str | None = Field(default=None, max_length=500)
    required: bool = False
    options: list[SurveyOptionIn] | None = Field(default=None, max_length=26)


class SurveyCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=100)


class SurveySaveRequest(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=1000)
    requireLogin: bool = False
    limitOnePerUser: bool = False
    startAt: datetime | None = None
    endAt: datetime | None = None
    questions: list[SurveyQuestionIn] = Field(default_factory=list, max_length=100)
