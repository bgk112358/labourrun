from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


def _validate_location_pair(latitude: float | None, longitude: float | None) -> None:
    if (latitude is None) != (longitude is None):
        raise ValueError("纬度和经度必须同时填写")
    if latitude is not None and not -90 <= latitude <= 90:
        raise ValueError("纬度必须在 -90 到 90 之间")
    if longitude is not None and not -180 <= longitude <= 180:
        raise ValueError("经度必须在 -180 到 180 之间")


class LocationIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    address: str | None = Field(default=None, max_length=500)
    latitude: float | None = None
    longitude: float | None = None

    @model_validator(mode="after")
    def validate_coordinates(self):
        _validate_location_pair(self.latitude, self.longitude)
        return self


class CheckinIn(BaseModel):
    enabled: bool = False
    methods: list[str] = Field(default_factory=list)
    beforeMinutes: int = Field(default=30, ge=0)
    afterMinutes: int = Field(default=0, ge=0)
    radius: int | None = Field(default=None, gt=0)


class ShareIn(BaseModel):
    title: str | None = Field(default=None, max_length=100)
    imageUrl: str | None = Field(default=None, max_length=500)


class SessionIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    startAt: datetime
    endAt: datetime
    locationName: str | None = Field(default=None, max_length=200)
    address: str | None = Field(default=None, max_length=500)
    latitude: float | None = None
    longitude: float | None = None
    quota: int = Field(gt=0)
    sort: int = 0
    status: int = 1
    formId: str | int | None = None

    @model_validator(mode="after")
    def validate_coordinates(self):
        _validate_location_pair(self.latitude, self.longitude)
        return self


class ActivityCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    subtitle: str | None = Field(default=None, max_length=200)
    coverUrl: str = Field(min_length=1, max_length=500)
    images: list[str] = Field(default_factory=list)
    categoryId: str | int
    categoryName: str | None = Field(default=None, max_length=50)
    summary: str | None = Field(default=None, max_length=500)
    content: str | None = None
    organizer: str | None = Field(default=None, max_length=100)
    contactName: str | None = Field(default=None, max_length=50)
    contactPhone: str | None = Field(default=None, max_length=20)
    signupStartAt: datetime
    signupEndAt: datetime
    startAt: datetime
    endAt: datetime
    location: LocationIn
    quota: int | None = Field(default=None, gt=0)
    registrationMode: Literal["fcfs", "audit", "lottery"] = "fcfs"
    waitlistEnabled: bool = False
    pendingOccupiesQuota: bool = True
    requireMemberNo: bool = False
    submitListVisibility: Literal["hidden", "avatar_nickname", "avatar", "count"] = "hidden"
    submitDisplayTiming: Literal["after_submit", "after_approved"] = "after_submit"
    submitDisplayContent: str | None = None
    submitDisplayImages: list[str] = Field(default_factory=list)
    registrationNotice: str | None = None
    maxRegistrationsPerUser: int = Field(default=1, ge=1, le=10)
    fee: int = Field(default=0, ge=0)
    paymentTimeoutMinutes: int = Field(default=15, gt=0)
    refundPolicy: dict | None = None
    checkin: CheckinIn = Field(default_factory=CheckinIn)
    remindBeforeMinutes: int = Field(default=120, ge=0)
    remindEnabled: bool = True
    share: ShareIn | None = None
    sort: int = 0
    sessions: list[SessionIn] = Field(default_factory=list)


class ActivityUpdateRequest(BaseModel):
    version: int
    title: str | None = Field(default=None, min_length=1, max_length=100)
    subtitle: str | None = Field(default=None, max_length=200)
    coverUrl: str | None = Field(default=None, min_length=1, max_length=500)
    images: list[str] | None = None
    categoryId: str | int | None = None
    categoryName: str | None = Field(default=None, max_length=50)
    summary: str | None = Field(default=None, max_length=500)
    content: str | None = None
    organizer: str | None = Field(default=None, max_length=100)
    contactName: str | None = Field(default=None, max_length=50)
    contactPhone: str | None = Field(default=None, max_length=20)
    signupStartAt: datetime | None = None
    signupEndAt: datetime | None = None
    startAt: datetime | None = None
    endAt: datetime | None = None
    location: LocationIn | None = None
    quota: int | None = Field(default=None, gt=0)
    registrationMode: Literal["fcfs", "audit", "lottery"] | None = None
    waitlistEnabled: bool | None = None
    pendingOccupiesQuota: bool | None = None
    requireMemberNo: bool | None = None
    submitListVisibility: Literal["hidden", "avatar_nickname", "avatar", "count"] | None = None
    submitDisplayTiming: Literal["after_submit", "after_approved"] | None = None
    submitDisplayContent: str | None = None
    submitDisplayImages: list[str] | None = None
    registrationNotice: str | None = None
    maxRegistrationsPerUser: int | None = Field(default=None, ge=1, le=10)
    fee: int | None = Field(default=None, ge=0)
    paymentTimeoutMinutes: int | None = Field(default=None, gt=0)
    refundPolicy: dict | None = None
    checkin: CheckinIn | None = None
    remindBeforeMinutes: int | None = Field(default=None, ge=0)
    remindEnabled: bool | None = None
    share: ShareIn | None = None
    sort: int | None = None


class SessionUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    startAt: datetime | None = None
    endAt: datetime | None = None
    locationName: str | None = Field(default=None, max_length=200)
    address: str | None = Field(default=None, max_length=500)
    latitude: float | None = None
    longitude: float | None = None
    quota: int | None = Field(default=None, gt=0)
    sort: int | None = None
    status: int | None = None
    formId: str | int | None = None

    @model_validator(mode="after")
    def validate_coordinates(self):
        _validate_location_pair(self.latitude, self.longitude)
        return self


class ActivityStaffItem(BaseModel):
    adminId: str | int
    staffRole: Literal["manager", "checkin"]


class ActivityStaffUpdateRequest(BaseModel):
    items: list[ActivityStaffItem] = Field(default_factory=list, max_length=200)
