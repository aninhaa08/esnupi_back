from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..extensions import db

CASCADE = "all, delete-orphan"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ---------- Catálogos ----------

class Species(db.Model):
    __tablename__ = "species"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)

    breeds: Mapped[list["Breed"]] = relationship(back_populates="species")
    vaccines: Mapped[list["Vaccine"]] = relationship(back_populates="species")


class Breed(db.Model):
    __tablename__ = "breeds"

    id: Mapped[int] = mapped_column(primary_key=True)
    species_id: Mapped[int] = mapped_column(ForeignKey("species.id"), index=True)
    name: Mapped[str] = mapped_column(String(80))

    species: Mapped["Species"] = relationship(back_populates="breeds")
    pets: Mapped[list["Pet"]] = relationship(back_populates="breed")


class Vaccine(db.Model):
    __tablename__ = "vaccines"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Opcional: vacinas sem espécie definida valem para qualquer uma
    species_id: Mapped[Optional[int]] = mapped_column(ForeignKey("species.id"))
    name: Mapped[str] = mapped_column(String(120))

    species: Mapped[Optional["Species"]] = relationship(back_populates="vaccines")


class Medication(db.Model):
    __tablename__ = "medications"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    category: Mapped[Optional[str]] = mapped_column(String(80))


class ServiceProvider(db.Model):
    __tablename__ = "service_providers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    service_type: Mapped[str] = mapped_column(String(60))  # veterinário, banho e tosa...
    phone: Mapped[Optional[str]] = mapped_column(String(30))


# ---------- Usuário e pet ----------

class User(db.Model):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    phone: Mapped[Optional[str]] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    pets: Mapped[list["Pet"]] = relationship(
        back_populates="user", cascade=CASCADE
    )


class Pet(db.Model):
    __tablename__ = "pets"
    __table_args__ = (
        CheckConstraint("gender IN ('M', 'F')", name="ck_pets_gender"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    breed_id: Mapped[int] = mapped_column(ForeignKey("breeds.id"))
    name: Mapped[str] = mapped_column(String(80))
    birth_date: Mapped[Optional[date]]
    gender: Mapped[str] = mapped_column(String(1))  # 'M' ou 'F'
    is_neutered: Mapped[bool] = mapped_column(default=False)

    user: Mapped["User"] = relationship(back_populates="pets")
    breed: Mapped["Breed"] = relationship(back_populates="pets")

    medication_records: Mapped[list["MedicationRecord"]] = relationship(
        back_populates="pet", cascade=CASCADE
    )
    diets: Mapped[list["Diet"]] = relationship(back_populates="pet", cascade=CASCADE)
    weight_history: Mapped[list["WeightHistory"]] = relationship(
        back_populates="pet", cascade=CASCADE
    )
    vet_visits: Mapped[list["VetVisit"]] = relationship(
        back_populates="pet", cascade=CASCADE
    )
    grooming_records: Mapped[list["GroomingRecord"]] = relationship(
        back_populates="pet", cascade=CASCADE
    )
    vaccine_records: Mapped[list["VaccineRecord"]] = relationship(
        back_populates="pet", cascade=CASCADE
    )


# ---------- Registros do pet ----------

class MedicationRecord(db.Model):
    __tablename__ = "medication_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    pet_id: Mapped[int] = mapped_column(ForeignKey("pets.id"), index=True)
    medication_id: Mapped[int] = mapped_column(ForeignKey("medications.id"))
    dosage: Mapped[str] = mapped_column(String(120))
    administration_date: Mapped[date]
    next_dose_date: Mapped[Optional[date]]

    pet: Mapped["Pet"] = relationship(back_populates="medication_records")
    medication: Mapped["Medication"] = relationship()


class Diet(db.Model):
    __tablename__ = "diets"

    id: Mapped[int] = mapped_column(primary_key=True)
    pet_id: Mapped[int] = mapped_column(ForeignKey("pets.id"), index=True)
    food_description: Mapped[str] = mapped_column(String(255))
    daily_amount: Mapped[Optional[str]] = mapped_column(String(80))
    start_date: Mapped[date]
    end_date: Mapped[Optional[date]]

    pet: Mapped["Pet"] = relationship(back_populates="diets")


class WeightHistory(db.Model):
    __tablename__ = "weight_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    pet_id: Mapped[int] = mapped_column(ForeignKey("pets.id"), index=True)
    weight_kg: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    measurement_date: Mapped[date]

    pet: Mapped["Pet"] = relationship(back_populates="weight_history")


class VetVisit(db.Model):
    __tablename__ = "vet_visits"

    id: Mapped[int] = mapped_column(primary_key=True)
    pet_id: Mapped[int] = mapped_column(ForeignKey("pets.id"), index=True)
    provider_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("service_providers.id")
    )
    visit_date: Mapped[datetime]
    reason: Mapped[str] = mapped_column(String(255))
    diagnosis: Mapped[Optional[str]] = mapped_column(Text)

    pet: Mapped["Pet"] = relationship(back_populates="vet_visits")
    provider: Mapped[Optional["ServiceProvider"]] = relationship()


class GroomingRecord(db.Model):
    __tablename__ = "grooming_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    pet_id: Mapped[int] = mapped_column(ForeignKey("pets.id"), index=True)
    provider_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("service_providers.id")
    )
    service_type: Mapped[str] = mapped_column(String(80))
    service_date: Mapped[datetime]
    next_appointment_date: Mapped[Optional[date]]

    pet: Mapped["Pet"] = relationship(back_populates="grooming_records")
    provider: Mapped[Optional["ServiceProvider"]] = relationship()


class VaccineRecord(db.Model):
    __tablename__ = "vaccine_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    pet_id: Mapped[int] = mapped_column(ForeignKey("pets.id"), index=True)
    vaccine_id: Mapped[int] = mapped_column(ForeignKey("vaccines.id"))
    provider_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("service_providers.id")
    )
    administered_date: Mapped[date]
    next_dose_date: Mapped[Optional[date]]

    pet: Mapped["Pet"] = relationship(back_populates="vaccine_records")
    vaccine: Mapped["Vaccine"] = relationship()
    provider: Mapped[Optional["ServiceProvider"]] = relationship()