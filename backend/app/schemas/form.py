from pydantic import BaseModel, Field


class FormFieldIn(BaseModel):
    id: str | int | None = None
    key: str = Field(min_length=1, max_length=50)
    type: str = Field(min_length=1, max_length=20)
    label: str = Field(min_length=1, max_length=100)
    placeholder: str | None = Field(default=None, max_length=200)
    required: bool = False
    options: list[dict] | None = None
    defaultValue: str | None = Field(default=None, max_length=500)
    validation: dict | None = None
    helpText: str | None = Field(default=None, max_length=200)
    sort: int = 0
    conditional: dict | None = None
    status: int = 1


class FormSaveRequest(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    fields: list[FormFieldIn] = Field(default_factory=list)
