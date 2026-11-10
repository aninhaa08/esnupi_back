from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, Field, model_validator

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
    provider_id: Optional[int] = None
    visit_date: datetime
    reason: str = Field(..., min_length=1, max_length=255)
    diagnosis: Optional[str] = None

class VetVisitUpdateSchema(BaseModel):
    provider_id: Optional[int] = None
    visit_date: Optional[datetime] = None
    reason: Optional[str] = Field(None, min_length=1, max_length=255)
    diagnosis: Optional[str] = None