from typing import Literal

from pydantic import BaseModel, Field


class PersonalityAnswerIn(BaseModel):
    questionId: int
    answer: Literal["A", "B"]


class PersonalitySubmitRequest(BaseModel):
    answers: list[PersonalityAnswerIn] = Field(default_factory=list, max_length=200)
    durationSeconds: int | None = Field(default=None, ge=0, le=86400)


class PersonalityTypeUpdateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    summary: str | None = Field(default=None, max_length=500)
    description: str | None = Field(default=None, max_length=5000)
    traits: str | None = Field(default=None, max_length=5000)
    strengths: str | None = Field(default=None, max_length=5000)
    growth: str | None = Field(default=None, max_length=5000)
    workStyle: str | None = Field(default=None, max_length=5000)
    relations: str | None = Field(default=None, max_length=5000)
    careers: str | None = Field(default=None, max_length=5000)
