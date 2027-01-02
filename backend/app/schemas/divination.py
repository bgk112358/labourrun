from typing import Literal

from pydantic import BaseModel, Field


class TarotDrawRequest(BaseModel):
    spreadCode: str = Field(min_length=1, max_length=30)
    question: str | None = Field(default=None, max_length=500)


class AstrologyChartRequest(BaseModel):
    birthDate: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    birthTime: str = Field(pattern=r"^\d{2}:\d{2}$")
    cityId: str = Field(min_length=1, max_length=50)
    question: str | None = Field(default=None, max_length=500)
    houseSystem: Literal["placidus", "whole"] = "placidus"


class SynastryPerson(BaseModel):
    birthDate: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    birthTime: str = Field(pattern=r"^\d{2}:\d{2}$")
    cityId: str = Field(min_length=1, max_length=50)


class AstrologySynastryRequest(BaseModel):
    personA: SynastryPerson
    personB: SynastryPerson
    houseSystem: Literal["placidus", "whole"] = "placidus"
    question: str | None = Field(default=None, max_length=500)


class IChingCastRequest(BaseModel):
    method: Literal["coins", "time"] = "coins"
    question: str | None = Field(default=None, max_length=500)


class TarotCardUpdateRequest(BaseModel):
    keyword: str | None = Field(default=None, max_length=100)
    keywords_upright: str | None = Field(default=None, max_length=200)
    meaning_upright: str | None = Field(default=None, max_length=5000)
    meaning_reversed: str | None = Field(default=None, max_length=5000)
    element: str | None = Field(default=None, max_length=20)
    astrology: str | None = Field(default=None, max_length=50)


class TarotSpreadSaveRequest(BaseModel):
    code: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=1, max_length=50)
    description: str | None = Field(default=None, max_length=500)
    positions: list[str] = Field(min_length=1, max_length=12)
    enabled: bool = True
    sort: int = Field(default=0, ge=0, le=99999)


class AstroSignUpdateRequest(BaseModel):
    name_cn: str = Field(min_length=1, max_length=20)
    dates: str | None = Field(default=None, max_length=30)
    element: str | None = Field(default=None, max_length=20)
    modality: str | None = Field(default=None, max_length=20)
    keywords: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    personality: str | None = Field(default=None, max_length=5000)
    love: str | None = Field(default=None, max_length=5000)
    career: str | None = Field(default=None, max_length=5000)
    compatibility: str | None = Field(default=None, max_length=5000)


class AstroPlanetUpdateRequest(BaseModel):
    name_cn: str = Field(min_length=1, max_length=20)
    keywords: str | None = Field(default=None, max_length=200)
    meaning: str | None = Field(default=None, max_length=5000)
    sort: int = Field(default=0, ge=0, le=9999)


class AstroHouseUpdateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=30)
    keywords: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=5000)


class AstroAspectUpdateRequest(BaseModel):
    name_cn: str = Field(min_length=1, max_length=30)
    nature: str | None = Field(default=None, max_length=20)
    orb: int = Field(default=6, ge=1, le=15)
    description: str | None = Field(default=None, max_length=5000)


AgeGroupKey = Literal["under18", "18_24", "25_34", "35_44", "45_54", "55_plus"]
FocusKey = Literal["general", "love", "career", "study", "social", "finance", "health"]


class DivinationInterpretRequest(BaseModel):
    recordId: str = Field(min_length=1, max_length=40)
    ageGroup: AgeGroupKey | None = None
    focus: FocusKey = "general"


class IChingUpdateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=20)
    full_name: str = Field(min_length=1, max_length=50)
    keywords: str | None = Field(default=None, max_length=100)
    interpretation: str | None = Field(default=None, max_length=5000)
    advice: str | None = Field(default=None, max_length=5000)


class DivinationCultureSaveRequest(BaseModel):
    category: str = Field(default="元素对照", max_length=30)
    title: str = Field(min_length=1, max_length=100)
    subtitle: str | None = Field(default=None, max_length=200)
    content: str = Field(min_length=1, max_length=10000)
    sort: int = Field(default=0, ge=0, le=99999)
    status: bool = True


class FortuneDrawRequest(BaseModel):
    question: str | None = Field(default=None, max_length=200)


class DreamAnalyzeRequest(BaseModel):
    dream: str = Field(min_length=2, max_length=400)


class FortuneSignUpdateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=50)
    level: str = Field(min_length=1, max_length=20)
    story: str | None = Field(default=None, max_length=100)
    poem: str = Field(min_length=1, max_length=2000)
    meaning: str = Field(min_length=1, max_length=5000)
    advice: str | None = Field(default=None, max_length=5000)
    keywords: str | None = Field(default=None, max_length=200)


class DreamEntrySaveRequest(BaseModel):
    keyword: str = Field(min_length=1, max_length=50)
    aliases: str | None = Field(default=None, max_length=500)
    category: str = Field(default="其他", max_length=30)
    luck: Literal["吉", "平", "凶"] = "平"
    title: str = Field(min_length=1, max_length=100)
    traditional: str = Field(min_length=1, max_length=5000)
    psychology: str = Field(min_length=1, max_length=5000)
    advice: str | None = Field(default=None, max_length=5000)
    sort: int = Field(default=0, ge=0, le=99999)
    status: bool = True
