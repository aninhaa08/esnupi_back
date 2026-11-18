from flask import Blueprint, jsonify
from sqlalchemy import select

from ..auth import get_owned_pet_or_404, login_required
from ..extensions import db
from ..models import Diet
from ..schemas.routine_schemas import DietCreateSchema, DietUpdateSchema
from ..validation import validate_json

bp = Blueprint("diets", __name__)

NOT_FOUND = "Dieta não encontrada."
INVALID_END_DATE = "A data de término não pode ser anterior à data de início."


def _serialize_diet(d: Diet) -> dict:
    return {
        "id": d.id,
        "pet_id": d.pet_id,
        "food_description": d.food_description,
        "daily_amount": d.daily_amount,
        "start_date": d.start_date.isoformat(),
        "end_date": d.end_date.isoformat() if d.end_date else None,
        "is_current": d.end_date is None,
    }


def _get_diet(pet_id: int, diet_id: int) -> Diet | None:
    return db.session.scalar(
        select(Diet).where(Diet.id == diet_id, Diet.pet_id == pet_id)
    )


def _dates_are_valid(diet: Diet) -> bool:
    return diet.end_date is None or diet.end_date >= diet.start_date


@bp.get("/pets/<int:pet_id>/diets")
@login_required
def list_diets(pet_id: int):
    pet = get_owned_pet_or_404(pet_id)
    stmt = (
        select(Diet)
        .where(Diet.pet_id == pet.id)
        .order_by(Diet.start_date.desc(), Diet.id.desc())
    )
    return jsonify([_serialize_diet(d) for d in db.session.scalars(stmt)]), 200


@bp.post("/pets/<int:pet_id>/diets")
@login_required
def create_diet(pet_id: int):
    pet = get_owned_pet_or_404(pet_id)
    data = validate_json(DietCreateSchema)

    diet = Diet(
        pet_id=pet.id,
        food_description=data.food_description,
        daily_amount=data.daily_amount or None,
        start_date=data.start_date,
        end_date=data.end_date,
    )
    if not _dates_are_valid(diet):
        return jsonify(error=INVALID_END_DATE), 422

    db.session.add(diet)
    db.session.commit()
    return jsonify(_serialize_diet(diet)), 201


@bp.get("/pets/<int:pet_id>/diets/<int:diet_id>")
@login_required
def get_diet(pet_id: int, diet_id: int):
    pet = get_owned_pet_or_404(pet_id)
    diet = _get_diet(pet.id, diet_id)
    if diet is None:
        return jsonify(error=NOT_FOUND), 404
    return jsonify(_serialize_diet(diet)), 200


@bp.route("/pets/<int:pet_id>/diets/<int:diet_id>", methods=["PUT", "PATCH"])
@login_required
def update_diet(pet_id: int, diet_id: int):
    pet = get_owned_pet_or_404(pet_id)
    diet = _get_diet(pet.id, diet_id)
    if diet is None:
        return jsonify(error=NOT_FOUND), 404

    data = validate_json(DietUpdateSchema)
    fields_set = data.model_fields_set

    start = data.start_date if "start_date" in fields_set else diet.start_date
    end = data.end_date if "end_date" in fields_set else diet.end_date
    if end is not None and end < start:
        return jsonify(error=INVALID_END_DATE), 422

    if "food_description" in fields_set:
        diet.food_description = data.food_description
    if "daily_amount" in fields_set:
        diet.daily_amount = data.daily_amount or None
    if "start_date" in fields_set:
        diet.start_date = data.start_date
    if "end_date" in fields_set:
        diet.end_date = data.end_date

    db.session.commit()
    return jsonify(_serialize_diet(diet)), 200


@bp.delete("/pets/<int:pet_id>/diets/<int:diet_id>")
@login_required
def delete_diet(pet_id: int, diet_id: int):
    pet = get_owned_pet_or_404(pet_id)
    diet = _get_diet(pet.id, diet_id)
    if diet is None:
        return jsonify(error=NOT_FOUND), 404

    db.session.delete(diet)
    db.session.commit()
    return "", 204
