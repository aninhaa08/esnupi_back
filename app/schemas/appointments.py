from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator


class UpcomingQuerySchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    days: Annotated[int, Field(ge=1, le=365)] = 30
    include_overdue: bool = False

    @field_validator("include_overdue", mode="before")
    @classmethod
    def parse_include_overdue(cls, value: object) -> object:
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"true", "1"}:
                return True
            if normalized in {"false", "0"}:
                return False
            raise ValueError("use 'true' ou 'false'")
        return value
