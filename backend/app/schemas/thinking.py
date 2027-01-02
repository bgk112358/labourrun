from typing import Literal

from pydantic import BaseModel, Field

TrainingLevel = Literal["beginner", "middle", "advanced"]


class ThinkingTrainingRequest(BaseModel):
    level: TrainingLevel
    durationSeconds: int = Field(ge=1, le=86400)
