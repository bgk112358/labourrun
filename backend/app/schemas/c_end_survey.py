from pydantic import BaseModel, Field


class SurveyAnswerSubmit(BaseModel):
    questionId: str | int
    selectedKeys: list[str] = Field(default_factory=list, max_length=50)
    text: str | None = Field(default=None, max_length=5000)


class SurveySubmitRequest(BaseModel):
    answers: list[SurveyAnswerSubmit] = Field(default_factory=list, max_length=200)
