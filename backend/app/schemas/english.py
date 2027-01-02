from typing import Literal

from pydantic import BaseModel, Field

EnglishLevel = Literal["A1", "A2", "B1", "B2", "C1", "C2"]
EnglishQuestionType = Literal["cloze", "reading"]


class EnglishQuestionIn(BaseModel):
    prompt: str = Field(min_length=1, max_length=500)
    options: list[str] = Field(min_length=4, max_length=4)
    answer: Literal["A", "B", "C", "D"]
    explanation: str | None = Field(default=None, max_length=2000)


class EnglishPassageSaveRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    level: EnglishLevel
    questionType: EnglishQuestionType
    source: str | None = Field(default=None, max_length=300)
    content: str = Field(min_length=1, max_length=20000)
    translation: str | None = Field(default=None, max_length=20000)
    status: bool = True
    sort: int = Field(default=0, ge=0, le=99999)
    questions: list[EnglishQuestionIn] = Field(default_factory=list, max_length=50)


class EnglishVocabCreateRequest(BaseModel):
    word: str = Field(min_length=1, max_length=64)
    level: EnglishLevel
    pos: str | None = Field(default=None, max_length=30)
    definition: str | None = Field(default=None, max_length=5000)


class EnglishVocabUpdateRequest(BaseModel):
    level: EnglishLevel | None = None
    pos: str | None = Field(default=None, max_length=30)
    definition: str | None = Field(default=None, max_length=5000)


class EnglishPassageImportRequest(BaseModel):
    passages: list[EnglishPassageSaveRequest] = Field(min_length=1, max_length=200)
