from typing import Literal

from pydantic import BaseModel, Field


class BuzzerChannelCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=20)


class BuzzerChannelJoinRequest(BaseModel):
    channelId: str | None = Field(default=None, max_length=40)
    code: str | None = Field(default=None, max_length=10)


class BuzzerInitiatorRequest(BaseModel):
    userId: str | None = Field(default=None, max_length=40)


class BuzzerOwnerTransferRequest(BaseModel):
    userId: str = Field(min_length=1, max_length=40)


class BuzzerRoundCreateRequest(BaseModel):
    type: Literal["text", "choice"]
    question: str = Field(min_length=1, max_length=500)
    options: list[str] | None = Field(default=None, max_length=4)
    correctOption: str | None = Field(default=None, max_length=2)
    durationSeconds: int | None = Field(default=None, ge=10, le=300)


class BuzzerAnswerRequest(BaseModel):
    answer: str | None = Field(default=None, max_length=300)
    option: str | None = Field(default=None, max_length=2)


class BuzzerJudgeRequest(BaseModel):
    answerId: str | None = Field(default=None, max_length=40)
    none: bool = False
