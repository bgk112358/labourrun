from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class BannerCreateRequest(BaseModel):
    imageUrl: str = Field(min_length=1, max_length=500)
    linkType: Literal["none", "activity", "url"] = "none"
    linkValue: str | None = Field(default=None, max_length=500)
    sort: int = 0
    status: int = Field(default=1, ge=0, le=1)
    startAt: datetime | None = None
    endAt: datetime | None = None


class BannerUpdateRequest(BaseModel):
    imageUrl: str | None = Field(default=None, min_length=1, max_length=500)
    linkType: Literal["none", "activity", "url"] | None = None
    linkValue: str | None = Field(default=None, max_length=500)
    sort: int | None = None
    status: int | None = Field(default=None, ge=0, le=1)
    startAt: datetime | None = None
    endAt: datetime | None = None


class NoticeCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    content: str = Field(min_length=1, max_length=5000)
    type: Literal["popup", "scroll"] = "scroll"
    sort: int = 0
    status: int = Field(default=1, ge=0, le=1)
    publishedAt: datetime | None = None


class NoticeUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=100)
    content: str | None = Field(default=None, min_length=1, max_length=5000)
    type: Literal["popup", "scroll"] | None = None
    sort: int | None = None
    status: int | None = Field(default=None, ge=0, le=1)
    publishedAt: datetime | None = None
