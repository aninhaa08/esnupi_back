from datetime import date
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

class PetCreateSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(..., min_length=1, max_length=100)
    breed_id: int
    birth_date: Optional[date] = None
    gender: str
    is_neutered: bool = False

    @field_validator("gender")
    @classmethod
    def validate_gender(cls, v: str) -> str:
        if v not in ("M", "F"):
            raise ValueError("O gênero deve ser estritamente 'M' ou 'F'.")
        return v

    @field_validator("birth_date")
    @classmethod
    def validate_birth_date(cls, v: Optional[date]) -> Optional[date]:
        if v and v > date.today():
            raise ValueError("A data de nascimento não pode ser no futuro.")
        return v


class PetUpdateSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: Optional[str] = Field(None, min_length=1, max_length=100)
    breed_id: Optional[int] = None
    birth_date: Optional[date] = None
    gender: Optional[str] = None
    is_neutered: Optional[bool] = None

    @field_validator("gender")
    @classmethod
    def validate_gender(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in ("M", "F"):
            raise ValueError("O gênero deve ser estritamente 'M' ou 'F'.")
        return v

    @field_validator("birth_date")
    @classmethod
    def validate_birth_date(cls, v: Optional[date]) -> Optional[date]:
        if v and v > date.today():
            raise ValueError("A data de nascimento não pode ser no futuro.")
        return v