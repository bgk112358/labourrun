from typing import Literal

from pydantic import BaseModel, Field

PushStatus = Literal[
    "pending",
    "entered",
    "waitlisted",
    "pending_payment",
    "approved",
    "checked_in",
]


class MessageTemplateUpdateRequest(BaseModel):
    templateId: str | None = Field(default=None, max_length=100)
    enabled: bool | None = None
    fields: dict[str, str] | None = None


class MessagePushRequest(BaseModel):
    activityId: str | int
    sessionId: str | int | None = None
    statuses: list[PushStatus] = Field(
        default_factory=lambda: ["approved", "checked_in"],
        min_length=1,
        max_length=6,
    )
    content: str = Field(min_length=1, max_length=20)
    userIds: list[str | int] | None = Field(default=None, max_length=500)
    activityName: str | None = Field(default=None, max_length=20)
    startTime: str | None = Field(default=None, max_length=30)
    location: str | None = Field(default=None, max_length=20)
