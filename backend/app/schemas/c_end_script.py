import json
from typing import Any

from pydantic import BaseModel, Field, model_validator


class SoloSubmitRequest(BaseModel):
    answers: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def check_size(self):
        encoded = json.dumps(self.answers, ensure_ascii=False, separators=(",", ":"))
        if len(encoded.encode("utf-8")) > 50 * 1024:
            raise ValueError("answers 不能超过 50KB")
        return self


class ScriptRoomCreateRequest(BaseModel):
    scriptId: str | int


class ScriptRoomJoinRequest(BaseModel):
    roomCode: str = Field(min_length=1, max_length=20)


class RoleClaimRequest(BaseModel):
    characterId: str | int


class RoleAssignRequest(BaseModel):
    userId: str | int
    characterId: str | int


class RoomSearchRequest(BaseModel):
    target: str = Field(min_length=1, max_length=100)


class RoomTaskRequest(BaseModel):
    completed: bool


class RoomVoteRequest(BaseModel):
    targetCharacterId: str | int | None = None


class RoomVisibilityRequest(BaseModel):
    isPublic: bool


class RoomKickRequest(BaseModel):
    userId: str | int
