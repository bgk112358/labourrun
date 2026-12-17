from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator



MAX_CLUE_IMAGES = 3


def _clean_image_urls(value: Any) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError("线索图片地址必须为数组")
    cleaned: list[str] = []
    for item in value:
        if item is None:
            continue
        text = str(item).strip()
        if not text:
            continue
        if len(text) > 500:
            raise ValueError("单张线索图片地址不能超过500个字符")
        if text not in cleaned:
            cleaned.append(text)
    if len(cleaned) > MAX_CLUE_IMAGES:
        raise ValueError(f"每条线索最多配置{MAX_CLUE_IMAGES}张图片")
    return cleaned


class ScriptBasePayload(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    subtitle: str | None = Field(default=None, max_length=200)
    coverUrl: str | None = Field(default=None, max_length=500)
    author: str | None = Field(default=None, max_length=100)
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    durationMinutes: int = Field(default=180, ge=5, le=600)
    minPlayers: int = Field(default=1, ge=1, le=12)
    maxPlayers: int = Field(default=1, ge=1, le=12)
    tags: list[str] = Field(default_factory=list, max_length=5)
    summary: str = Field(default="", max_length=500)
    background: str | None = None
    notice: str | None = None
    searchPointsPerAct: int = Field(default=1, ge=0, le=5)
    truthContent: str | None = None
    hostGuide: str | None = None
    sortOrder: int = 0

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in value:
            text = str(item).strip()
            if not text:
                continue
            if len(text) > 12:
                raise ValueError("单个标签不能超过12个字符")
            if text not in cleaned:
                cleaned.append(text)
        if len(cleaned) > 5:
            raise ValueError("标签最多5个")
        return cleaned

    @model_validator(mode="after")
    def validate_players(self):
        if self.minPlayers > self.maxPlayers:
            raise ValueError("最少人数不能大于最多人数")
        return self


class ScriptCreateRequest(ScriptBasePayload):
    gameMode: Literal["multi", "solo"] = "multi"


class ScriptRoleActIn(BaseModel):
    actNo: int = Field(ge=1, le=20)
    content: str = Field(default="", max_length=50000)


class ScriptRoleIn(BaseModel):
    key: str = Field(min_length=1, max_length=64)
    name: str = Field(default="", max_length=50)
    emoji: str | None = Field(default=None, max_length=20)
    avatarUrl: str | None = Field(default=None, max_length=500)
    publicProfile: str = Field(default="", max_length=500)
    isAnswer: bool = False
    sortOrder: int = 0
    actContents: list[ScriptRoleActIn] = Field(default_factory=list, max_length=20)


class ScriptActIn(BaseModel):
    actNo: int = Field(ge=1, le=20)
    title: str = Field(default="", max_length=100)
    publicContent: str = Field(default="", max_length=50000)
    hostTips: str | None = Field(default=None, max_length=20000)


class ScriptClueIn(BaseModel):
    actNo: int = Field(ge=1, le=20)
    clueType: Literal["public", "searchable", "private"]
    characterKey: str | None = Field(default=None, max_length=64)
    title: str = Field(default="", max_length=100)
    content: str = Field(default="", max_length=5000)
    imageUrls: list[str] = Field(default_factory=list, max_length=MAX_CLUE_IMAGES)
    searchTarget: str | None = Field(default=None, max_length=100)
    searchLimit: int = Field(default=1, ge=1, le=20)
    sortOrder: int = 0

    @field_validator("imageUrls", mode="before")
    @classmethod
    def validate_image_urls(cls, value: Any) -> list[str]:
        return _clean_image_urls(value)


class ScriptTaskIn(BaseModel):
    actNo: int = Field(ge=1, le=20)
    characterKey: str = Field(default="", max_length=64)
    title: str = Field(default="", max_length=100)
    description: str | None = Field(default=None, max_length=2000)
    sortOrder: int = 0


class ScriptVoteIn(BaseModel):
    actNo: int = Field(ge=1, le=20)
    title: str = Field(default="", max_length=100)
    description: str | None = Field(default=None, max_length=2000)
    allowAbstain: bool = True
    isCulpritVote: bool = False
    sortOrder: int = 0


class ScriptEndingIn(BaseModel):
    endingType: Literal["correct", "wrong"]
    title: str = Field(default="", max_length=100)
    content: str = Field(default="", max_length=50000)


class ScriptSoloClueIn(BaseModel):
    title: str = Field(default="", max_length=100)
    content: str = Field(default="", max_length=5000)
    imageUrls: list[str] = Field(default_factory=list, max_length=MAX_CLUE_IMAGES)
    sortOrder: int = 0

    @field_validator("imageUrls", mode="before")
    @classmethod
    def validate_image_urls(cls, value: Any) -> list[str]:
        return _clean_image_urls(value)


class ScriptSoloOptionIn(BaseModel):
    key: str = Field(default="", max_length=20)
    text: str = Field(default="", max_length=500)


class ScriptSoloQuestionIn(BaseModel):
    questionType: Literal["single", "multiple", "judge"]
    prompt: str = Field(default="", max_length=2000)
    options: list[ScriptSoloOptionIn] = Field(default_factory=list, max_length=8)
    correctAnswer: str | list[str] | None = None
    explanation: str = Field(default="", max_length=2000)
    score: int = Field(default=20, ge=1, le=100)
    sortOrder: int = 0


class ScriptSaveRequest(ScriptBasePayload):
    roles: list[ScriptRoleIn] = Field(default_factory=list, max_length=12)
    acts: list[ScriptActIn] = Field(default_factory=list, max_length=20)
    clues: list[ScriptClueIn] = Field(default_factory=list, max_length=200)
    tasks: list[ScriptTaskIn] = Field(default_factory=list, max_length=200)
    votes: list[ScriptVoteIn] = Field(default_factory=list, max_length=50)
    endings: list[ScriptEndingIn] = Field(default_factory=list, max_length=2)
    soloClues: list[ScriptSoloClueIn] = Field(default_factory=list, max_length=100)
    soloQuestions: list[ScriptSoloQuestionIn] = Field(default_factory=list, max_length=100)
