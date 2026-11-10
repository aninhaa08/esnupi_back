from datetime import date, datetime, timedelta, timezone

from flask import Blueprint, jsonify, request
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import aliased

from ..auth import current_user, login_required
from ..extensions import db
from ..models import (
    GroomingRecord,
    Medication,
    MedicationRecord,
    Pet,
    Vaccine,
    VaccineRecord,
)
from ..schemas.appointments import UpcomingQuerySchema

bp = Blueprint("appointments", __name__)


def _date_iso(value: date | datetime) -> str:
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat()
    return value.isoformat()


@bp.get("/appointments/upcoming")
@login_required
def upcoming():
    query = UpcomingQuerySchema.model_validate(
        {
            "days": request.args.get("days", 30),
            "include_overdue": request.args.get("include_overdue", False),
        }
    )
    today = datetime.now(timezone.utc).date()
    start_date = today - timedelta(days=30) if query.include_overdue else today
    end_date = today + timedelta(days=query.days)
    end_exclusive = end_date + timedelta(days=1)
    user_id = current_user().id
    appointments = []

    newer_vaccine_record = aliased(VaccineRecord)
    # Registro mais novo substitui o lembrete, mesmo sem próxima dose.
    vaccine_query = (
        select(
            VaccineRecord.id,
            VaccineRecord.next_dose_date,
            Vaccine.name,
            Pet.id,
            Pet.name,
        )
        .join(Pet, VaccineRecord.pet_id == Pet.id)
        .join(Vaccine, VaccineRecord.vaccine_id == Vaccine.id)
        .where(
            Pet.user_id == user_id,
            VaccineRecord.next_dose_date.is_not(None),
            VaccineRecord.next_dose_date >= start_date,
            VaccineRecord.next_dose_date < end_exclusive,
            ~select(1)
            .select_from(newer_vaccine_record)
            .where(
                newer_vaccine_record.pet_id == VaccineRecord.pet_id,
                newer_vaccine_record.vaccine_id == VaccineRecord.vaccine_id,
                or_(
                    newer_vaccine_record.administered_date
                    > VaccineRecord.administered_date,
                    and_(
                        newer_vaccine_record.administered_date
                        == VaccineRecord.administered_date,
                        newer_vaccine_record.id > VaccineRecord.id,
                    ),
                ),
            )
            .exists(),
        )
    )
    for record_id, due_date, title, pet_id, pet_name in db.session.execute(
        vaccine_query
    ):
        appointments.append(
            {
                "type": "vaccine",
                "title": title,
                "date": _date_iso(due_date),
                "pet_id": pet_id,
                "pet_name": pet_name,
                "record_id": record_id,
            }
        )

    newer_medication_record = aliased(MedicationRecord)
    # Registro mais novo substitui o lembrete, mesmo sem próxima dose.
    medication_query = (
        select(
            MedicationRecord.id,
            MedicationRecord.next_dose_date,
            Medication.name,
            Pet.id,
            Pet.name,
        )
        .join(Pet, MedicationRecord.pet_id == Pet.id)
        .join(Medication, MedicationRecord.medication_id == Medication.id)
        .where(
            Pet.user_id == user_id,
            MedicationRecord.next_dose_date.is_not(None),
            MedicationRecord.next_dose_date >= start_date,
            MedicationRecord.next_dose_date < end_exclusive,
            ~select(1)
            .select_from(newer_medication_record)
            .where(
                newer_medication_record.pet_id == MedicationRecord.pet_id,
                newer_medication_record.medication_id
                == MedicationRecord.medication_id,
                or_(
                    newer_medication_record.administration_date
                    > MedicationRecord.administration_date,
                    and_(
                        newer_medication_record.administration_date
                        == MedicationRecord.administration_date,
                        newer_medication_record.id > MedicationRecord.id,
                    ),
                ),
            )
            .exists(),
        )
    )
    for record_id, due_date, title, pet_id, pet_name in db.session.execute(
        medication_query
    ):
        appointments.append(
            {
                "type": "medication",
                "title": title,
                "date": _date_iso(due_date),
                "pet_id": pet_id,
                "pet_name": pet_name,
                "record_id": record_id,
            }
        )

    grooming_query = (
        select(
            GroomingRecord.id,
            GroomingRecord.next_appointment_date,
            GroomingRecord.service_type,
            Pet.id,
            Pet.name,
        )
        .join(Pet, GroomingRecord.pet_id == Pet.id)
        .where(
            Pet.user_id == user_id,
            GroomingRecord.next_appointment_date.is_not(None),
            GroomingRecord.next_appointment_date >= start_date,
            GroomingRecord.next_appointment_date < end_exclusive,
        )
    )
    for record_id, due_date, title, pet_id, pet_name in db.session.execute(
        grooming_query
    ):
        appointments.append(
            {
                "type": "grooming",
                "title": title,
                "date": _date_iso(due_date),
                "pet_id": pet_id,
                "pet_name": pet_name,
                "record_id": record_id,
            }
        )

    appointments.sort(key=lambda item: (item["date"], item["pet_id"], item["type"]))
    return jsonify(appointments)
