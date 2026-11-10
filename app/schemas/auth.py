import re
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AuthSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Annotated[str, Field(min_length=3, max_length=255)]

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        if isinstance(value, str):
            value = value.strip().lower()
            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
                raise ValueError("deve ser um e-mail válido")
        return value


class RegisterSchema(AuthSchema):
    name: Annotated[str, Field(min_length=1, max_length=120)]
    password: Annotated[str, Field(min_length=8)]
    phone: Annotated[str | None, Field(max_length=30)] = None

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class LoginSchema(AuthSchema):
    password: str
