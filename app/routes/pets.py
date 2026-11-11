from flask import Blueprint, jsonify
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from ..auth import current_user, login_required
from ..extensions import db
from ..models import Breed, Pet
from ..schemas.pet_schemas import PetCreateSchema, PetUpdateSchema
from ..validation import validate_json

bp = Blueprint("pets", __name__)


def _serialize_pet(pet: Pet) -> dict:
    return {
        "id": pet.id,
        "user_id": pet.user_id,
        "name": pet.name,
        "breed_id": pet.breed_id,
        "breed_name": pet.breed.name if pet.breed else None,
        "birth_date": pet.birth_date.isoformat() if pet.birth_date else None,
        "gender": pet.gender,
        "is_neutered": pet.is_neutered,
    }


@bp.get("/pets")
@login_required
def list_pets():
    user = current_user()
    stmt = (
        select(Pet)
        .options(joinedload(Pet.breed))
        .where(Pet.user_id == user.id)
        .order_by(Pet.name.asc())
    )
    pets = db.session.scalars(stmt).all()
    return jsonify([_serialize_pet(p) for p in pets]), 200


@bp.post("/pets")
@login_required
def create_pet():
    user = current_user()
    data = validate_json(PetCreateSchema)

    breed = db.session.get(Breed, data.breed_id)
    if not breed:
        return jsonify(error="Raça não encontrada"), 422

    new_pet = Pet(
        user_id=user.id,
        name=data.name,
        breed_id=data.breed_id,
        birth_date=data.birth_date,
        gender=data.gender,
        is_neutered=data.is_neutered,
    )

    db.session.add(new_pet)
    db.session.commit()

    return jsonify(_serialize_pet(new_pet)), 201


@bp.get("/pets/<int:pet_id>")
@login_required
def get_pet(pet_id: int):
    user = current_user()
    stmt = (
        select(Pet)
        .options(joinedload(Pet.breed))
        .where(Pet.id == pet_id, Pet.user_id == user.id)
    )
    pet = db.session.scalar(stmt)
    if not pet:
        return jsonify(error="Pet não encontrado"), 404

    return jsonify(_serialize_pet(pet)), 200


@bp.route("/pets/<int:pet_id>", methods=["PUT", "PATCH"])
@login_required
def update_pet(pet_id: int):
    user = current_user()
    stmt = (
        select(Pet)
        .options(joinedload(Pet.breed))
        .where(Pet.id == pet_id, Pet.user_id == user.id)
    )
    pet = db.session.scalar(stmt)
    if not pet:
        return jsonify(error="Pet não encontrado"), 404

    data = validate_json(PetUpdateSchema)
    fields_set = data.model_fields_set

    if "breed_id" in fields_set and data.breed_id is not None:
        breed = db.session.get(Breed, data.breed_id)
        if not breed:
            return jsonify(error="Raça não encontrada"), 422
        pet.breed_id = data.breed_id

    if "name" in fields_set and data.name is not None:
        pet.name = data.name
    if "birth_date" in fields_set:
        pet.birth_date = data.birth_date
    if "gender" in fields_set and data.gender is not None:
        pet.gender = data.gender
    if "is_neutered" in fields_set and data.is_neutered is not None:
        pet.is_neutered = data.is_neutered

    db.session.commit()

    return jsonify(_serialize_pet(pet)), 200


@bp.delete("/pets/<int:pet_id>")
@login_required
def delete_pet(pet_id: int):
    user = current_user()
    stmt = select(Pet).where(Pet.id == pet_id, Pet.user_id == user.id)
    pet = db.session.scalar(stmt)
    if not pet:
        return jsonify(error="Pet não encontrado"), 404

    db.session.delete(pet)
    db.session.commit()

    return "", 204