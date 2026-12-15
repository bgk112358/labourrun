from typing import Literal

from pydantic import BaseModel, Field


class AuditRequest(BaseModel):
    action: Literal["approve", "reject"]
    remark: str | None = Field(default=None, max_length=500)


class RegistrationCancelRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=200)
