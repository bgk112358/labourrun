from pydantic import BaseModel, Field


class ManualCheckinRequest(BaseModel):
    registrationId: str | int
    remark: str | None = Field(default=None, max_length=200)
    force: bool = False
