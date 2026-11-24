from datetime import date, datetime, timezone
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

class VaccineRecordCreateSchema(BaseModel):
    vaccine_id: int
    provider_id: Optional[int] = None
    administered_date: date
    next_dose_date: Optional[date] = None

    @model_validator(mode="after")
    def validate_dates(self) -> "VaccineRecordCreateSchema":
        if self.next_dose_date and self.next_dose_date < self.administered_date:
            raise ValueError("A data da próxima dose não pode ser anterior à data de aplicação.")
        return self


class VaccineRecordUpdateSchema(BaseModel):
    vaccine_id: Optional[int] = None
    provider_id: Optional[int] = None
    administered_date: Optional[date] = None
    next_dose_date: Optional[date] = None

    @model_validator(mode="after")
    def validate_dates(self) -> "VaccineRecordUpdateSchema":
        if self.next_dose_date and self.administered_date and self.next_dose_date < self.administered_date:
            raise ValueError("A data da próxima dose não pode ser anterior à data de aplicação.")
        return self


class MedicationRecordCreateSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    medication_id: int
    dosage: str = Field(..., min_length=1, max_length=50)
    administration_date: date
    next_dose_date: Optional[date] = None

    @model_validator(mode="after")
    def validate_dates(self) -> "MedicationRecordCreateSchema":
        if self.next_dose_date and self.next_dose_date < self.administration_date:
            raise ValueError("A data da próxima dose não pode ser anterior à data de administração.")
        return self


class MedicationRecordUpdateSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    medication_id: Optional[int] = None
    dosage: Optional[str] = Field(None, min_length=1, max_length=50)
    administration_date: Optional[date] = None
    next_dose_date: Optional[date] = None

    @model_validator(mode="after")
    def validate_dates(self) -> "MedicationRecordUpdateSchema":
        if self.next_dose_date and self.administration_date and self.next_dose_date < self.administration_date:
            raise ValueError("A data da próxima dose não pode ser anterior à data de administração.")
        return self


class VetVisitCreateSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    provider_id: Optional[int] = None
    visit_date: datetime
    reason: str = Field(..., min_length=1, max_length=255)
    diagnosis: Optional[str] = None

    @field_validator("visit_date")
    @classmethod
    def ensure_utc(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            return v.replace(tzinfo=timezone.utc)
        return v.astimezone(timezone.utc)


class VetVisitUpdateSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    provider_id: Optional[int] = None
    visit_date: Optional[datetime] = None
    reason: Optional[str] = Field(None, min_length=1, max_length=255)
    diagnosis: Optional[str] = None

    @field_validator("visit_date")
    @classmethod
    def ensure_utc(cls, v: Optional[datetime]) -> Optional[datetime]:
        if v is None:
            return None
        if v.tzinfo is None:
            return v.replace(tzinfo=timezone.utc)
        return v.astimezone(timezone.utc)