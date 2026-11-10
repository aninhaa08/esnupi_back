from datetime import date
from flask import Blueprint, jsonify
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from ..auth import current_user, login_required
from ..extensions import db
from ..models import Breed, Pet
from ..validation import validate_json

bp = Blueprint("pets", __name__)


class PetCreateSchema(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    breed_id: int
    birth_date: date | None = None
    gender: str
    is_neutered: bool = False

    @field_validator("gender")
    @classmethod
    def validate_gender(cls, v: str) -> str:
        if v not in ("M", "F"):
            raise ValueError("O gênero deve ser estritamente 'M' ou 'F'.")
        return v

    @field_validator("birth_date")
    @classmethod
    def validate_birth_date(cls, v: date | None) -> date | None:
        if v and v > date.today():
            raise ValueError("A data de nascimento não pode ser no futuro.")
        return v


class PetUpdateSchema(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    breed_id: int | None = None
    birth_date: date | None = None
    gender: str | None = None
    is_neutered: bool | None = None

    @field_validator("gender")
    @classmethod
    def validate_gender(cls, v: str | None) -> str | None:
        if v and v not in ("M", "F"):
            raise ValueError("O gênero deve ser estritamente 'M' ou 'F'.")
        return v

    @field_validator("birth_date")
    @classmethod
    def validate_birth_date(cls, v: date | None) -> date | None:
        if v and v > date.today():
            raise ValueError("A data de nascimento não pode ser no futuro.")
        return v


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

    return (
        jsonify(
            [
                {
                    "id": p.id,
                    "name": p.name,
                    "breed_id": p.breed_id,
                    "breed_name": p.breed.name if p.breed else None,
                    "birth_date": p.birth_date.isoformat()
                    if p.birth_date
                    else None,
                    "gender": p.gender,
                    "is_neutered": p.is_neutered,
                }
                for p in pets
            ]
        ),
        200,
    )


@bp.post("/pets")
@login_required
def create_pet():
    user = current_user()
    
    # Valida usando o helper da B1 (que já trata erros de validação retornando 422)
    data = validate_json(PetCreateSchema)

    # Verificação de negócio: garantir que a raça existe no catálogo (evita IntegrityError / 500)
    breed = db.session.get(Breed, data.breed_id)
    if not breed:
        return jsonify(error="Raça não encontrada"), 422

    new_pet = Pet(
        user_id=user.id,  # Usa exclusivamente o ID do token JWT
        name=data.name,
        breed_id=data.breed_id,
        birth_date=data.birth_date,
        gender=data.gender,
        is_neutered=data.is_neutered,
    )

    db.session.add(new_pet)
    db.session.commit()

    return (
        jsonify(
            {
                "id": new_pet.id,
                "name": new_pet.name,
                "breed_id": new_pet.breed_id,
                "birth_date": new_pet.birth_date.isoformat()
                if new_pet.birth_date
                else None,
                "gender": new_pet.gender,
                "is_neutered": new_pet.is_neutered,
            }
        ),
        201,
    )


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

    return (
        jsonify(
            {
                "id": pet.id,
                "name": pet.name,
                "breed_id": pet.breed_id,
                "breed_name": pet.breed.name if pet.breed else None,
                "birth_date": pet.birth_date.isoformat()
                if pet.birth_date
                else None,
                "gender": pet.gender,
                "is_neutered": pet.is_neutered,
            }
        ),
        200,
    )


@bp.put("/pets/<int:pet_id>")
@login_required
def update_pet(pet_id: int):
    user = current_user()
    stmt = select(Pet).where(Pet.id == pet_id, Pet.user_id == user.id)
    pet = db.session.scalar(stmt)
    if not pet:
        return jsonify(error="Pet não encontrado"), 404

    data = validate_json(PetUpdateSchema)

    if data.breed_id is not None:
        breed = db.session.get(Breed, data.breed_id)
        if not breed:
            return jsonify(error="Raça não encontrada"), 422
        pet.breed_id = data.breed_id

    if data.name is not None:
        pet.name = data.name
    if data.birth_date is not None:
        pet.birth_date = data.birth_date
    if data.gender is not None:
        pet.gender = data.gender
    if data.is_neutered is not None:
        pet.is_neutered = data.is_neutered

    db.session.commit()

    return (
        jsonify(
            {
                "id": pet.id,
                "name": pet.name,
                "breed_id": pet.breed_id,
                "birth_date": pet.birth_date.isoformat()
                if pet.birth_date
                else None,
                "gender": pet.gender,
                "is_neutered": pet.is_neutered,
            }
        ),
        200,
    )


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