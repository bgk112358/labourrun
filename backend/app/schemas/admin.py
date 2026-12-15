from typing import Literal

from pydantic import BaseModel, Field


class AdminLoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=128)


class AdminPasswordChangeRequest(BaseModel):
    oldPassword: str = Field(min_length=1, max_length=128)
    newPassword: str = Field(min_length=8, max_length=32)


class BlacklistCreateRequest(BaseModel):
    type: Literal["phone", "name"]
    value: str = Field(min_length=1, max_length=100)
    reason: str | None = Field(default=None, max_length=500)


class AdminRolesUpdateRequest(BaseModel):
    roleCodes: list[Literal["activity_admin", "project_admin"]] = Field(default_factory=list, max_length=2)


class AdminCreateRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_]+$")
    realName: str | None = Field(default=None, max_length=50)
    phone: str | None = Field(default=None, max_length=20)
    password: str = Field(min_length=8, max_length=32)
    roleCodes: list[Literal["activity_admin", "project_admin"]] = Field(
        min_length=1, max_length=2
    )


class AdminStatusRequest(BaseModel):
    status: Literal["normal", "disabled"]


class AdminPasswordResetRequest(BaseModel):
    password: str = Field(min_length=8, max_length=32)
