from flask import Blueprint, jsonify
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from ..auth import current_user, login_required
from ..extensions import db
from ..models import Pet, ServiceProvider, Vaccine, VaccineRecord
from ..schemas.clinical_schemas import (
    VaccineRecordCreateSchema,
    VaccineRecordUpdateSchema,
)
from ..validation import validate_json

bp = Blueprint("vaccine_records", __name__)


def get_user_pet_or_404(pet_id: int, user_id: int) -> Pet | None:
    stmt = (
        select(Pet)
        .options(joinedload(Pet.breed))
        .where(Pet.id == pet_id, Pet.user_id == user_id)
    )
    return db.session.scalar(stmt)


def _serialize_vaccine_record(r: VaccineRecord) -> dict:
    return {
        "id": r.id,
        "pet_id": r.pet_id,
        "vaccine_id": r.vaccine_id,
        "vaccine_name": r.vaccine.name if r.vaccine else None,
        "provider_id": r.provider_id,
        "provider_name": r.provider.name if r.provider else None,
        "administered_date": r.administered_date.isoformat() if r.administered_date else None,
        "next_dose_date": r.next_dose_date.isoformat() if r.next_dose_date else None,
    }


@bp.get("/pets/<int:pet_id>/vaccines")
@login_required
def list_vaccine_records(pet_id: int):
    user = current_user()
    pet = get_user_pet_or_404(pet_id, user.id)
    if not pet:
        return jsonify(error="Pet não encontrado"), 404

    stmt = (
        select(VaccineRecord)
        .options(joinedload(VaccineRecord.vaccine), joinedload(VaccineRecord.provider))
        .where(VaccineRecord.pet_id == pet.id)
        .order_by(VaccineRecord.administered_date.desc())
    )
    records = db.session.scalars(stmt).all()

    return jsonify([_serialize_vaccine_record(r) for r in records]), 200


@bp.post("/pets/<int:pet_id>/vaccines")
@login_required
def create_vaccine_record(pet_id: int):
    user = current_user()
    pet = get_user_pet_or_404(pet_id, user.id)
    if not pet:
        return jsonify(error="Pet não encontrado"), 404

    validated = validate_json(VaccineRecordCreateSchema)

    vaccine = db.session.get(Vaccine, validated.vaccine_id)
    if not vaccine:
        return jsonify(error="Vacina não encontrada"), 422

    if validated.provider_id is not None:
        provider = db.session.get(ServiceProvider, validated.provider_id)
        if not provider:
            return jsonify(error="Prestador de serviço não encontrado"), 422

    if vaccine.species_id is not None and pet.breed and pet.breed.species_id != vaccine.species_id:
        return jsonify(error="Vacina incompatível com a espécie do pet"), 422

    record = VaccineRecord(
        pet_id=pet.id,
        vaccine_id=validated.vaccine_id,
        provider_id=validated.provider_id,
        administered_date=validated.administered_date,
        next_dose_date=validated.next_dose_date,
    )

    db.session.add(record)
    db.session.commit()

    return jsonify(_serialize_vaccine_record(record)), 201


@bp.get("/pets/<int:pet_id>/vaccines/<int:record_id>")
@login_required
def get_vaccine_record(pet_id: int, record_id: int):
    user = current_user()
    pet = get_user_pet_or_404(pet_id, user.id)
    if not pet:
        return jsonify(error="Pet não encontrado"), 404

    stmt = (
        select(VaccineRecord)
        .options(joinedload(VaccineRecord.vaccine), joinedload(VaccineRecord.provider))
        .where(VaccineRecord.id == record_id, VaccineRecord.pet_id == pet.id)
    )
    record = db.session.scalar(stmt)
    if not record:
        return jsonify(error="Registro de vacina não encontrado"), 404

    return jsonify(_serialize_vaccine_record(record)), 200


@bp.route("/pets/<int:pet_id>/vaccines/<int:record_id>", methods=["PUT", "PATCH"])
@login_required
def update_vaccine_record(pet_id: int, record_id: int):
    user = current_user()
    pet = get_user_pet_or_404(pet_id, user.id)
    if not pet:
        return jsonify(error="Pet não encontrado"), 404

    stmt = (
        select(VaccineRecord)
        .options(joinedload(VaccineRecord.vaccine), joinedload(VaccineRecord.provider))
        .where(VaccineRecord.id == record_id, VaccineRecord.pet_id == pet.id)
    )
    record = db.session.scalar(stmt)
    if not record:
        return jsonify(error="Registro de vacina não encontrado"), 404

    validated = validate_json(VaccineRecordUpdateSchema)
    fields_set = validated.model_fields_set

    if "vaccine_id" in fields_set and validated.vaccine_id is not None:
        vaccine = db.session.get(Vaccine, validated.vaccine_id)
        if not vaccine:
            return jsonify(error="Vacina não encontrada"), 422
        if vaccine.species_id is not None and pet.breed and pet.breed.species_id != vaccine.species_id:
            return jsonify(error="Vacina incompatível com a espécie do pet"), 422
        record.vaccine_id = validated.vaccine_id

    if "provider_id" in fields_set:
        if validated.provider_id is not None:
            provider = db.session.get(ServiceProvider, validated.provider_id)
            if not provider:
                return jsonify(error="Prestador de serviço não encontrado"), 422
        record.provider_id = validated.provider_id

    if "administered_date" in fields_set and validated.administered_date is not None:
        record.administered_date = validated.administered_date

    if "next_dose_date" in fields_set:
        record.next_dose_date = validated.next_dose_date

    if record.next_dose_date and record.next_dose_date < record.administered_date:
        return jsonify(error="A data da próxima dose não pode ser anterior à data de aplicação."), 422

    db.session.commit()

    return jsonify(_serialize_vaccine_record(record)), 200


@bp.delete("/pets/<int:pet_id>/vaccines/<int:record_id>")
@login_required
def delete_vaccine_record(pet_id: int, record_id: int):
    user = current_user()
    pet = get_user_pet_or_404(pet_id, user.id)
    if not pet:
        return jsonify(error="Pet não encontrado"), 404

    stmt = select(VaccineRecord).where(
        VaccineRecord.id == record_id, VaccineRecord.pet_id == pet.id
    )
    record = db.session.scalar(stmt)
    if not record:
        return jsonify(error="Registro de vacina não encontrado"), 404

    db.session.delete(record)
    db.session.commit()

    return "", 204