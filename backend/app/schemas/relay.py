from typing import Literal

from pydantic import BaseModel, Field


class RelayCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=2000)
    remarkExample: str | None = Field(default=None, max_length=200)
    visible: bool = False
    status: Literal["open", "closed"] = "open"
    capacity: int = Field(default=0, ge=0, le=99999)
    phoneRequired: bool = False
    activityTime: str | None = Field(default=None, max_length=100)
    sort: int = Field(default=0, ge=0, le=99999)


class RelayUpdateRequest(RelayCreateRequest):
    pass


class RelayEntryRequest(BaseModel):
    remark: str = Field(min_length=1, max_length=200)
    phone: str | None = Field(default=None, max_length=20)
