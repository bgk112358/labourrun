from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    code: int = 0
    message: str = "ok"
    data: T | None = None
    traceId: str | None = None


class Page(BaseModel, Generic[T]):
    list: list[T]
    page: int
    pageSize: int
    total: int


class ValidationErrorItem(BaseModel):
    field: str
    message: str
