from pydantic import BaseModel


class LotteryDrawRequest(BaseModel):
    sessionId: str | int | None = None
