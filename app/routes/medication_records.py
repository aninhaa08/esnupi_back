from flask import Blueprint, jsonify, request
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from ..auth import current_user, login_required
from ..extensions import db
from ..models import Pet, Medication, MedicationRecord
from ..schemas.clinical_schemas import MedicationRecordCreateSchema, MedicationRecordUpdateSchema

bp = Blueprint("medication_records", __name__)

def get_user_pet_or_404(pet_id: int, user_id: int):
    stmt = select(Pet).options(joinedload(Pet.breed)).where(Pet.id == pet_id, Pet.user_id == user_id)
    return db.session.scalar(stmt)

@bp.get("/pets/<int:pet_id>/medications")
@login_required
def list_medication_records(pet_id: int):
    user = current_user()
    pet = get_user_pet_or_404(pet_id, user.id)
    if not pet:
        return jsonify({"error": "Pet não encontrado"}), 404

    stmt = (
        select(MedicationRecord)
        .options(joinedload(MedicationRecord.medication))
        .where(MedicationRecord.pet_id == pet.id)
        .order_by(MedicationRecord.administration_date.desc())
    )
    records = db.session.scalars(stmt).all()

    return jsonify([
        {
            "id": r.id,
            "pet_id": r.pet_id,
            "medication_id": r.medication_id,
            "medication_name": r.medication.name if r.medication else None,
            "dosage": r.dosage,
            "administration_date": r.administration_date.isoformat() if r.administration_date else None,
            "next_dose_date": r.next_dose_date.isoformat() if r.next_dose_date else None,
        }
        for r in records
    ]), 200

@bp.post("/pets/<int:pet_id>/medications")
@login_required
def create_medication_record(pet_id: int):
    user = current_user()
    pet = get_user_pet_or_404(pet_id, user.id)
    if not pet:
        return jsonify({"error": "Pet não encontrado"}), 404

    data = request.get_json() or {}
    try:
        validated = MedicationRecordCreateSchema(**data)
    except ValidationError as e:
        return jsonify({"error": e.errors()[0]["msg"]}), 422

    medication = db.session.get(Medication, validated.medication_id)
    if not medication:
        return jsonify({"error": "Medicamento não encontrado"}), 422

    record = MedicationRecord(
        pet_id=pet.id,
        medication_id=validated.medication_id,
        dosage=validated.dosage,
        administration_date=validated.administration_date,
        next_dose_date=validated.next_dose_date,
    )

    db.session.add(record)
    db.session.commit()

    return jsonify({
        "id": record.id,
        "pet_id": record.pet_id,
        "medication_id": record.medication_id,
        "dosage": record.dosage,
        "administration_date": record.administration_date.isoformat() if record.administration_date else None,
        "next_dose_date": record.next_dose_date.isoformat() if record.next_dose_date else None,
    }), 201

@bp.get("/pets/<int:pet_id>/medications/<int:record_id>")
@login_required
def get_medication_record(pet_id: int, record_id: int):
    user = current_user()
    pet = get_user_pet_or_404(pet_id, user.id)
    if not pet:
        return jsonify({"error": "Pet não encontrado"}), 404

    stmt = (
        select(MedicationRecord)
        .options(joinedload(MedicationRecord.medication))
        .where(MedicationRecord.id == record_id, MedicationRecord.pet_id == pet.id)
    )
    record = db.session.scalar(stmt)
    if not record:
        return jsonify({"error": "Registro de medicamento não encontrado"}), 404

    return jsonify({
        "id": record.id,
        "pet_id": record.pet_id,
        "medication_id": record.medication_id,
        "medication_name": record.medication.name if record.medication else None,
        "dosage": record.dosage,
        "administration_date": record.administration_date.isoformat() if record.administration_date else None,
        "next_dose_date": record.next_dose_date.isoformat() if record.next_dose_date else None,
    }), 200

@bp.put("/pets/<int:pet_id>/medications/<int:record_id>")
@login_required
def update_medication_record(pet_id: int, record_id: int):
    user = current_user()
    pet = get_user_pet_or_404(pet_id, user.id)
    if not pet:
        return jsonify({"error": "Pet não encontrado"}), 404

    stmt = select(MedicationRecord).where(MedicationRecord.id == record_id, MedicationRecord.pet_id == pet.id)
    record = db.session.scalar(stmt)
    if not record:
        return jsonify({"error": "Registro de medicamento não encontrado"}), 404

    data = request.get_json() or {}
    try:
        validated = MedicationRecordUpdateSchema(**data)
    except ValidationError as e:
        return jsonify({"error": e.errors()[0]["msg"]}), 422

    if validated.medication_id is not None:
        medication = db.session.get(Medication, validated.medication_id)
        if not medication:
            return jsonify({"error": "Medicamento não encontrado"}), 422
        record.medication_id = validated.medication_id

    if validated.dosage is not None:
        record.dosage = validated.dosage

    if validated.administration_date is not None:
        record.administration_date = validated.administration_date

    if validated.next_dose_date is not None:
        record.next_dose_date = validated.next_dose_date
    elif "next_dose_date" in data and data["next_dose_date"] is None:
        record.next_dose_date = None

    if record.next_dose_date and record.next_dose_date < record.administration_date:
        return jsonify({"error": "A data da próxima dose não pode ser anterior à data de administração."}), 422

    db.session.commit()

    return jsonify({
        "id": record.id,
        "pet_id": record.pet_id,
        "medication_id": record.medication_id,
        "dosage": record.dosage,
        "administration_date": record.administration_date.isoformat() if record.administration_date else None,
        "next_dose_date": record.next_dose_date.isoformat() if record.next_dose_date else None,
    }), 200

@bp.delete("/pets/<int:pet_id>/medications/<int:record_id>")
@login_required
def delete_medication_record(pet_id: int, record_id: int):
    user = current_user()
    pet = get_user_pet_or_404(pet_id, user.id)
    if not pet:
        return jsonify({"error": "Pet não encontrado"}), 404

    stmt = select(MedicationRecord).where(MedicationRecord.id == record_id, MedicationRecord.pet_id == pet.id)
    record = db.session.scalar(stmt)
    if not record:
        return jsonify({"error": "Registro de medicamento não encontrado"}), 404

    db.session.delete(record)
    db.session.commit()

    return "", 204