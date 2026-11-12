from datetime import date, datetime, timezone
from decimal import Decimal
from typing import ClassVar, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _to_utc(value: Optional[datetime]) -> Optional[datetime]:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class _UpdateSchema(BaseModel):

    model_config = ConfigDict(str_strip_whitespace=True)
    NOT_NULL: ClassVar[tuple[str, ...]] = ()

    @model_validator(mode="after")
    def reject_null_required(self):
        for field in self.NOT_NULL:
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"O campo '{field}' não pode ser nulo.")
        return self


class ServiceProviderCreateSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(..., min_length=1, max_length=120)
    service_type: str = Field(..., min_length=1, max_length=60)
    phone: Optional[str] = Field(None, max_length=30)


class ServiceProviderUpdateSchema(_UpdateSchema):
    NOT_NULL = ("name", "service_type")

    name: Optional[str] = Field(None, min_length=1, max_length=120)
    service_type: Optional[str] = Field(None, min_length=1, max_length=60)
    phone: Optional[str] = Field(None, max_length=30)


class GroomingRecordCreateSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    provider_id: Optional[int] = None
    service_type: str = Field(..., min_length=1, max_length=80)
    service_date: datetime
    next_appointment_date: Optional[date] = None

    @field_validator("service_date")
    @classmethod
    def normalize_utc(cls, v: Optional[datetime]) -> Optional[datetime]:
        v = _to_utc(v)
        return v.replace(tzinfo=None) if v else None


class GroomingRecordUpdateSchema(_UpdateSchema):
    NOT_NULL = ("service_type", "service_date")

    provider_id: Optional[int] = None
    service_type: Optional[str] = Field(None, min_length=1, max_length=80)
    service_date: Optional[datetime] = None
    next_appointment_date: Optional[date] = None

    @field_validator("service_date")
    @classmethod
    def normalize_utc(cls, v: Optional[datetime]) -> Optional[datetime]:
        v = _to_utc(v)
        return v.replace(tzinfo=None) if v else None


class DietCreateSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    food_description: str = Field(..., min_length=1, max_length=255)
    daily_amount: Optional[str] = Field(None, max_length=80)
    start_date: date
    end_date: Optional[date] = None


class DietUpdateSchema(_UpdateSchema):
    NOT_NULL = ("food_description", "start_date")

    food_description: Optional[str] = Field(None, min_length=1, max_length=255)
    daily_amount: Optional[str] = Field(None, max_length=80)
    start_date: Optional[date] = None
    end_date: Optional[date] = None


def _not_in_future(value: Optional[date]) -> Optional[date]:
    if value and value > date.today():
        raise ValueError("A data da pesagem não pode ser no futuro.")
    return value


class WeightCreateSchema(BaseModel):
    weight_kg: Decimal = Field(..., gt=0, max_digits=6, decimal_places=2)
    measurement_date: date

    @field_validator("measurement_date")
    @classmethod
    def not_in_future(cls, v: Optional[date]) -> Optional[date]:
        return _not_in_future(v)


class WeightUpdateSchema(_UpdateSchema):
    NOT_NULL = ("weight_kg", "measurement_date")

    weight_kg: Optional[Decimal] = Field(None, gt=0, max_digits=6, decimal_places=2)
    measurement_date: Optional[date] = None

    @field_validator("measurement_date")
    @classmethod
    def not_in_future(cls, v: Optional[date]) -> Optional[date]:
        return _not_in_future(v)
