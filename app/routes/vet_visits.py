from flask import Blueprint, jsonify, request
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from ..auth import current_user, login_required
from ..extensions import db
from ..models import Pet, ServiceProvider, VetVisit
from ..schemas.clinical_schemas import VetVisitCreateSchema, VetVisitUpdateSchema

bp = Blueprint("vet_visits", __name__)

def get_user_pet_or_404(pet_id: int, user_id: int):
    stmt = select(Pet).options(joinedload(Pet.breed)).where(Pet.id == pet_id, Pet.user_id == user_id)
    return db.session.scalar(stmt)

@bp.get("/pets/<int:pet_id>/vet-visits")
@login_required
def list_vet_visits(pet_id: int):
    user = current_user()
    pet = get_user_pet_or_404(pet_id, user.id)
    if not pet:
        return jsonify({"error": "Pet não encontrado"}), 404

    stmt = (
        select(VetVisit)
        .options(joinedload(VetVisit.provider))
        .where(VetVisit.pet_id == pet.id)
        .order_by(VetVisit.visit_date.desc())
    )
    visits = db.session.scalars(stmt).all()

    return jsonify([
        {
            "id": v.id,
            "pet_id": v.pet_id,
            "provider_id": v.provider_id,
            "provider_name": v.provider.name if v.provider else None,
            "visit_date": v.visit_date.isoformat() if v.visit_date else None,
            "reason": v.reason,
            "diagnosis": v.diagnosis,
        }
        for v in visits
    ]), 200

@bp.post("/pets/<int:pet_id>/vet-visits")
@login_required
def create_vet_visit(pet_id: int):
    user = current_user()
    pet = get_user_pet_or_404(pet_id, user.id)
    if not pet:
        return jsonify({"error": "Pet não encontrado"}), 404

    data = request.get_json() or {}
    try:
        validated = VetVisitCreateSchema(**data)
    except ValidationError as e:
        return jsonify({"error": e.errors()[0]["msg"]}), 422

    if validated.provider_id is not None:
        provider = db.session.get(ServiceProvider, validated.provider_id)
        if not provider:
            return jsonify({"error": "Prestador de serviço não encontrado"}), 422

    visit = VetVisit(
        pet_id=pet.id,
        provider_id=validated.provider_id,
        visit_date=validated.visit_date,
        reason=validated.reason,
        diagnosis=validated.diagnosis,
    )

    db.session.add(visit)
    db.session.commit()

    return jsonify({
        "id": visit.id,
        "pet_id": visit.pet_id,
        "provider_id": visit.provider_id,
        "visit_date": visit.visit_date.isoformat() if visit.visit_date else None,
        "reason": visit.reason,
        "diagnosis": visit.diagnosis,
    }), 201

@bp.get("/pets/<int:pet_id>/vet-visits/<int:record_id>")
@login_required
def get_vet_visit(pet_id: int, record_id: int):
    user = current_user()
    pet = get_user_pet_or_404(pet_id, user.id)
    if not pet:
        return jsonify({"error": "Pet não encontrado"}), 404

    stmt = (
        select(VetVisit)
        .options(joinedload(VetVisit.provider))
        .where(VetVisit.id == record_id, VetVisit.pet_id == pet.id)
    )
    visit = db.session.scalar(stmt)
    if not visit:
        return jsonify({"error": "Consulta veterinária não encontrada"}), 404

    return jsonify({
        "id": visit.id,
        "pet_id": visit.pet_id,
        "provider_id": visit.provider_id,
        "provider_name": visit.provider.name if visit.provider else None,
        "visit_date": visit.visit_date.isoformat() if visit.visit_date else None,
        "reason": visit.reason,
        "diagnosis": visit.diagnosis,
    }), 200

@bp.put("/pets/<int:pet_id>/vet-visits/<int:record_id>")
@login_required
def update_vet_visit(pet_id: int, record_id: int):
    user = current_user()
    pet = get_user_pet_or_404(pet_id, user.id)
    if not pet:
        return jsonify({"error": "Pet não encontrado"}), 404

    stmt = select(VetVisit).where(VetVisit.id == record_id, VetVisit.pet_id == pet.id)
    visit = db.session.scalar(stmt)
    if not visit:
        return jsonify({"error": "Consulta veterinária não encontrada"}), 404

    data = request.get_json() or {}
    try:
        validated = VetVisitUpdateSchema(**data)
    except ValidationError as e:
        return jsonify({"error": e.errors()[0]["msg"]}), 422

    if validated.provider_id is not None:
        provider = db.session.get(ServiceProvider, validated.provider_id)
        if not provider:
            return jsonify({"error": "Prestador de serviço não encontrado"}), 422
        visit.provider_id = validated.provider_id
    elif "provider_id" in data and data["provider_id"] is None:
        visit.provider_id = None

    if validated.visit_date is not None:
        visit.visit_date = validated.visit_date
    if validated.reason is not None:
        visit.reason = validated.reason
    if validated.diagnosis is not None:
        visit.diagnosis = validated.diagnosis
    elif "diagnosis" in data and data["diagnosis"] is None:
        visit.diagnosis = None

    db.session.commit()

    return jsonify({
        "id": visit.id,
        "pet_id": visit.pet_id,
        "provider_id": visit.provider_id,
        "visit_date": visit.visit_date.isoformat() if visit.visit_date else None,
        "reason": visit.reason,
        "diagnosis": visit.diagnosis,
    }), 200

@bp.delete("/pets/<int:pet_id>/vet-visits/<int:record_id>")
@login_required
def delete_vet_visit(pet_id: int, record_id: int):
    user = current_user()
    pet = get_user_pet_or_404(pet_id, user.id)
    if not pet:
        return jsonify({"error": "Pet não encontrado"}), 404

    stmt = select(VetVisit).where(VetVisit.id == record_id, VetVisit.pet_id == pet.id)
    visit = db.session.scalar(stmt)
    if not visit:
        return jsonify({"error": "Consulta veterinária não encontrada"}), 404

    db.session.delete(visit)
    db.session.commit()

    return "", 204