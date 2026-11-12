from flask import Blueprint, jsonify
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from ..auth import get_owned_pet_or_404, login_required
from ..extensions import db
from ..models import GroomingRecord, ServiceProvider
from ..schemas.routine_schemas import (
    GroomingRecordCreateSchema,
    GroomingRecordUpdateSchema,
)
from ..serializers import iso_datetime
from ..validation import validate_json

bp = Blueprint("grooming_records", __name__)

NOT_FOUND = "Registro de banho e tosa não encontrado."
INVALID_NEXT_DATE = (
    "A data do próximo agendamento não pode ser anterior à data do serviço."
)


def _serialize_grooming(r: GroomingRecord) -> dict:
    return {
        "id": r.id,
        "pet_id": r.pet_id,
        "provider_id": r.provider_id,
        "provider_name": r.provider.name if r.provider else None,
        "service_type": r.service_type,
        "service_date": iso_datetime(r.service_date),
        "next_appointment_date": (
            r.next_appointment_date.isoformat() if r.next_appointment_date else None
        ),
    }


def _get_record(pet_id: int, record_id: int) -> GroomingRecord | None:
    stmt = (
        select(GroomingRecord)
        .options(joinedload(GroomingRecord.provider))
        .where(GroomingRecord.id == record_id, GroomingRecord.pet_id == pet_id)
    )
    return db.session.scalar(stmt)


def _provider_exists(provider_id: int | None) -> bool:
    return provider_id is None or db.session.get(ServiceProvider, provider_id) is not None


def _next_date_is_valid(record: GroomingRecord) -> bool:
    if record.next_appointment_date is None:
        return True
    return record.next_appointment_date >= record.service_date.date()


@bp.get("/pets/<int:pet_id>/grooming")
@login_required
def list_grooming_records(pet_id: int):
    pet = get_owned_pet_or_404(pet_id)
    stmt = (
        select(GroomingRecord)
        .options(joinedload(GroomingRecord.provider))
        .where(GroomingRecord.pet_id == pet.id)
        .order_by(GroomingRecord.service_date.desc(), GroomingRecord.id.desc())
    )
    records = db.session.scalars(stmt).all()
    return jsonify([_serialize_grooming(r) for r in records]), 200


@bp.post("/pets/<int:pet_id>/grooming")
@login_required
def create_grooming_record(pet_id: int):
    pet = get_owned_pet_or_404(pet_id)
    data = validate_json(GroomingRecordCreateSchema)

    if not _provider_exists(data.provider_id):
        return jsonify(error="Prestador de serviço não encontrado."), 422

    record = GroomingRecord(
        pet_id=pet.id,
        provider_id=data.provider_id,
        service_type=data.service_type,
        service_date=data.service_date,
        next_appointment_date=data.next_appointment_date,
    )
    if not _next_date_is_valid(record):
        return jsonify(error=INVALID_NEXT_DATE), 422

    db.session.add(record)
    db.session.commit()
    return jsonify(_serialize_grooming(record)), 201


@bp.get("/pets/<int:pet_id>/grooming/<int:record_id>")
@login_required
def get_grooming_record(pet_id: int, record_id: int):
    pet = get_owned_pet_or_404(pet_id)
    record = _get_record(pet.id, record_id)
    if record is None:
        return jsonify(error=NOT_FOUND), 404
    return jsonify(_serialize_grooming(record)), 200


@bp.route("/pets/<int:pet_id>/grooming/<int:record_id>", methods=["PUT", "PATCH"])
@login_required
def update_grooming_record(pet_id: int, record_id: int):
    pet = get_owned_pet_or_404(pet_id)
    record = _get_record(pet.id, record_id)
    if record is None:
        return jsonify(error=NOT_FOUND), 404

    data = validate_json(GroomingRecordUpdateSchema)
    fields_set = data.model_fields_set

    if "provider_id" in fields_set and not _provider_exists(data.provider_id):
        return jsonify(error="Prestador de serviço não encontrado."), 422

    service_date = (
        data.service_date if "service_date" in fields_set else record.service_date
    )
    next_date = (
        data.next_appointment_date
        if "next_appointment_date" in fields_set
        else record.next_appointment_date
    )
    if next_date is not None and next_date < service_date.date():
        return jsonify(error=INVALID_NEXT_DATE), 422

    if "provider_id" in fields_set:
        record.provider_id = data.provider_id
    if "service_type" in fields_set:
        record.service_type = data.service_type
    if "service_date" in fields_set:
        record.service_date = data.service_date
    if "next_appointment_date" in fields_set:
        record.next_appointment_date = data.next_appointment_date

    db.session.commit()
    return jsonify(_serialize_grooming(record)), 200


@bp.delete("/pets/<int:pet_id>/grooming/<int:record_id>")
@login_required
def delete_grooming_record(pet_id: int, record_id: int):
    pet = get_owned_pet_or_404(pet_id)
    record = _get_record(pet.id, record_id)
    if record is None:
        return jsonify(error=NOT_FOUND), 404

    db.session.delete(record)
    db.session.commit()
    return "", 204
