from flask import Blueprint, jsonify
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from ..auth import current_user, login_required
from ..extensions import db
from ..models import Pet, ServiceProvider, VetVisit
from ..schemas.clinical_schemas import VetVisitCreateSchema, VetVisitUpdateSchema
from ..validation import validate_json

bp = Blueprint("vet_visits", __name__)


def get_user_pet_or_404(pet_id: int, user_id: int) -> Pet | None:
    stmt = select(Pet).where(Pet.id == pet_id, Pet.user_id == user_id)
    return db.session.scalar(stmt)


def _serialize_vet_visit(v: VetVisit) -> dict:
    return {
        "id": v.id,
        "pet_id": v.pet_id,
        "provider_id": v.provider_id,
        "provider_name": v.provider.name if v.provider else None,
        "visit_date": v.visit_date.isoformat() if v.visit_date else None,
        "reason": v.reason,
        "diagnosis": v.diagnosis,
    }


@bp.get("/pets/<int:pet_id>/vet-visits")
@login_required
def list_vet_visits(pet_id: int):
    user = current_user()
    pet = get_user_pet_or_404(pet_id, user.id)
    if not pet:
        return jsonify(error="Pet não encontrado"), 404

    stmt = (
        select(VetVisit)
        .options(joinedload(VetVisit.provider))
        .where(VetVisit.pet_id == pet.id)
        .order_by(VetVisit.visit_date.desc())
    )
    visits = db.session.scalars(stmt).all()

    return jsonify([_serialize_vet_visit(v) for v in visits]), 200


@bp.post("/pets/<int:pet_id>/vet-visits")
@login_required
def create_vet_visit(pet_id: int):
    user = current_user()
    pet = get_user_pet_or_404(pet_id, user.id)
    if not pet:
        return jsonify(error="Pet não encontrado"), 404

    validated = validate_json(VetVisitCreateSchema)

    if validated.provider_id is not None:
        provider = db.session.get(ServiceProvider, validated.provider_id)
        if not provider:
            return jsonify(error="Prestador de serviço não encontrado"), 422

    visit = VetVisit(
        pet_id=pet.id,
        provider_id=validated.provider_id,
        visit_date=validated.visit_date,
        reason=validated.reason,
        diagnosis=validated.diagnosis,
    )

    db.session.add(visit)
    db.session.commit()

    return jsonify(_serialize_vet_visit(visit)), 201


@bp.get("/pets/<int:pet_id>/vet-visits/<int:record_id>")
@login_required
def get_vet_visit(pet_id: int, record_id: int):
    user = current_user()
    pet = get_user_pet_or_404(pet_id, user.id)
    if not pet:
        return jsonify(error="Pet não encontrado"), 404

    stmt = (
        select(VetVisit)
        .options(joinedload(VetVisit.provider))
        .where(VetVisit.id == record_id, VetVisit.pet_id == pet.id)
    )
    visit = db.session.scalar(stmt)
    if not visit:
        return jsonify(error="Consulta veterinária não encontrada"), 404

    return jsonify(_serialize_vet_visit(visit)), 200


@bp.route("/pets/<int:pet_id>/vet-visits/<int:record_id>", methods=["PUT", "PATCH"])
@login_required
def update_vet_visit(pet_id: int, record_id: int):
    user = current_user()
    pet = get_user_pet_or_404(pet_id, user.id)
    if not pet:
        return jsonify(error="Pet não encontrado"), 404

    stmt = (
        select(VetVisit)
        .options(joinedload(VetVisit.provider))
        .where(VetVisit.id == record_id, VetVisit.pet_id == pet.id)
    )
    visit = db.session.scalar(stmt)
    if not visit:
        return jsonify(error="Consulta veterinária não encontrada"), 404

    validated = validate_json(VetVisitUpdateSchema)
    fields_set = validated.model_fields_set

    if "provider_id" in fields_set:
        if validated.provider_id is not None:
            provider = db.session.get(ServiceProvider, validated.provider_id)
            if not provider:
                return jsonify(error="Prestador de serviço não encontrado"), 422
        visit.provider_id = validated.provider_id

    if "visit_date" in fields_set and validated.visit_date is not None:
        visit.visit_date = validated.visit_date
    if "reason" in fields_set and validated.reason is not None:
        visit.reason = validated.reason
    if "diagnosis" in fields_set:
        visit.diagnosis = validated.diagnosis

    db.session.commit()

    return jsonify(_serialize_vet_visit(visit)), 200


@bp.delete("/pets/<int:pet_id>/vet-visits/<int:record_id>")
@login_required
def delete_vet_visit(pet_id: int, record_id: int):
    user = current_user()
    pet = get_user_pet_or_404(pet_id, user.id)
    if not pet:
        return jsonify(error="Pet não encontrado"), 404

    stmt = select(VetVisit).where(
        VetVisit.id == record_id, VetVisit.pet_id == pet.id
    )
    visit = db.session.scalar(stmt)
    if not visit:
        return jsonify(error="Consulta veterinária não encontrada"), 404

    db.session.delete(visit)
    db.session.commit()

    return "", 204