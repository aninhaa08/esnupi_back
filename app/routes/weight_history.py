from decimal import Decimal

from flask import Blueprint, jsonify
from sqlalchemy import select

from ..auth import get_owned_pet_or_404, login_required
from ..extensions import db
from ..models import WeightHistory
from ..schemas.routine_schemas import WeightCreateSchema, WeightUpdateSchema
from ..utils.http import api_error, date_arg
from ..validation import validate_json

bp = Blueprint("weight_history", __name__)

NOT_FOUND = "Registro de peso não encontrado."
TWO_PLACES = Decimal("0.01")


def _kg(value: Decimal) -> str:
    return str(Decimal(value).quantize(TWO_PLACES))


def _serialize_weight(w: WeightHistory) -> dict:
    return {
        "id": w.id,
        "pet_id": w.pet_id,
        "weight_kg": _kg(w.weight_kg),
        "measurement_date": w.measurement_date.isoformat(),
    }


def _get_weight(pet_id: int, weight_id: int) -> WeightHistory | None:
    return db.session.scalar(
        select(WeightHistory).where(
            WeightHistory.id == weight_id, WeightHistory.pet_id == pet_id
        )
    )


def _filtered_weights(pet_id: int) -> list[WeightHistory]:
    start = date_arg("from")
    end = date_arg("to")
    if start and end and start > end:
        api_error(422, "O parâmetro 'from' não pode ser posterior a 'to'.")

    stmt = select(WeightHistory).where(WeightHistory.pet_id == pet_id)
    if start:
        stmt = stmt.where(WeightHistory.measurement_date >= start)
    if end:
        stmt = stmt.where(WeightHistory.measurement_date <= end)
    stmt = stmt.order_by(WeightHistory.measurement_date.asc(), WeightHistory.id.asc())
    return list(db.session.scalars(stmt))


@bp.get("/pets/<int:pet_id>/weights")
@login_required
def list_weights(pet_id: int):
    pet = get_owned_pet_or_404(pet_id)
    return jsonify([_serialize_weight(w) for w in _filtered_weights(pet.id)]), 200


@bp.get("/pets/<int:pet_id>/weights/chart")
@login_required
def weight_chart(pet_id: int):
    pet = get_owned_pet_or_404(pet_id)
    weights = _filtered_weights(pet.id)

    points = [
        {"date": w.measurement_date.isoformat(), "weight_kg": _kg(w.weight_kg)}
        for w in weights
    ]
    summary = None
    if weights:
        values = [Decimal(w.weight_kg) for w in weights]
        summary = {
            "first_kg": _kg(values[0]),
            "latest_kg": _kg(values[-1]),
            "min_kg": _kg(min(values)),
            "max_kg": _kg(max(values)),
            "change_kg": _kg(values[-1] - values[0]),
            "count": len(values),
        }

    return jsonify(pet_id=pet.id, unit="kg", points=points, summary=summary), 200


@bp.post("/pets/<int:pet_id>/weights")
@login_required
def create_weight(pet_id: int):
    pet = get_owned_pet_or_404(pet_id)
    data = validate_json(WeightCreateSchema)

    weight = WeightHistory(
        pet_id=pet.id,
        weight_kg=data.weight_kg,
        measurement_date=data.measurement_date,
    )
    db.session.add(weight)
    db.session.commit()
    return jsonify(_serialize_weight(weight)), 201


@bp.get("/pets/<int:pet_id>/weights/<int:weight_id>")
@login_required
def get_weight(pet_id: int, weight_id: int):
    pet = get_owned_pet_or_404(pet_id)
    weight = _get_weight(pet.id, weight_id)
    if weight is None:
        return jsonify(error=NOT_FOUND), 404
    return jsonify(_serialize_weight(weight)), 200


@bp.route("/pets/<int:pet_id>/weights/<int:weight_id>", methods=["PUT", "PATCH"])
@login_required
def update_weight(pet_id: int, weight_id: int):
    pet = get_owned_pet_or_404(pet_id)
    weight = _get_weight(pet.id, weight_id)
    if weight is None:
        return jsonify(error=NOT_FOUND), 404

    data = validate_json(WeightUpdateSchema)
    fields_set = data.model_fields_set
    if "weight_kg" in fields_set:
        weight.weight_kg = data.weight_kg
    if "measurement_date" in fields_set:
        weight.measurement_date = data.measurement_date

    db.session.commit()
    return jsonify(_serialize_weight(weight)), 200


@bp.delete("/pets/<int:pet_id>/weights/<int:weight_id>")
@login_required
def delete_weight(pet_id: int, weight_id: int):
    pet = get_owned_pet_or_404(pet_id)
    weight = _get_weight(pet.id, weight_id)
    if weight is None:
        return jsonify(error=NOT_FOUND), 404

    db.session.delete(weight)
    db.session.commit()
    return "", 204
