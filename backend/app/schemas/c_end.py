import json
import re
from typing import Any

from pydantic import BaseModel, Field, model_validator

PHONE_RE = re.compile(r"^1[3-9]\d{9}$")


class WechatLoginRequest(BaseModel):
    code: str = Field(min_length=1, max_length=128)


class PhoneBindRequest(BaseModel):
    code: str = Field(min_length=1, max_length=128)


class UserUpdateRequest(BaseModel):
    nickname: str | None = Field(default=None, min_length=1, max_length=30)
    avatarUrl: str | None = Field(default=None, max_length=500)
    realName: str | None = Field(default=None, min_length=1, max_length=50)
    memberNo: str | None = Field(default=None, max_length=50)
    # 个人主体无法使用微信手机号组件时，允许手动填写手机号（不做短信验证）
    phone: str | None = Field(default=None, max_length=20)

    @model_validator(mode="after")
    def at_least_one(self):
        if not any(
            value is not None
            for value in (
                self.nickname,
                self.avatarUrl,
                self.realName,
                self.memberNo,
                self.phone,
            )
        ):
            raise ValueError("至少需要修改一个字段")
        if self.avatarUrl is not None and self.avatarUrl:
            if not (
                self.avatarUrl.startswith("https://")
                or self.avatarUrl.startswith("/uploads/")
            ):
                raise ValueError("avatarUrl 必须使用 HTTPS 或本地上传地址")
        if self.phone is not None and self.phone and not PHONE_RE.fullmatch(self.phone):
            raise ValueError("手机号格式不正确")
        return self


class RegistrationCreateRequest(BaseModel):
    sessionId: str | int | None = None
    formVersion: int = Field(ge=1)
    formData: dict[str, Any] = Field(default_factory=dict)
    agreementAccepted: bool = False

    @model_validator(mode="after")
    def check_size(self):
        encoded = json.dumps(self.formData, ensure_ascii=False, separators=(",", ":"))
        if len(encoded.encode("utf-8")) > 50 * 1024:
            raise ValueError("formData 不能超过 50KB")
        return self


class RegistrationCancelRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=200)
