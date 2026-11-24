from flask import Blueprint, abort, jsonify
from sqlalchemy import or_, select

from ..extensions import db
from ..models import Breed, Medication, Species, Vaccine
from ..utils.http import int_arg

bp = Blueprint("catalogs", __name__)


def _serialize_species(species: Species) -> dict:
    return {"id": species.id, "name": species.name}


def _serialize_breed(breed: Breed) -> dict:
    return {"id": breed.id, "species_id": breed.species_id, "name": breed.name}


def _serialize_vaccine(vaccine: Vaccine) -> dict:
    return {"id": vaccine.id, "species_id": vaccine.species_id, "name": vaccine.name}


def _serialize_medication(medication: Medication) -> dict:
    return {"id": medication.id, "name": medication.name, "category": medication.category}


def _species_or_404(species_id: int) -> Species:
    species = db.session.get(Species, species_id)
    if species is None:
        abort(404, description="Espécie não encontrada.")
    return species


@bp.get("/species")
def list_species():
    species = db.session.scalars(select(Species).order_by(Species.name)).all()
    return jsonify([_serialize_species(s) for s in species])


@bp.get("/species/<int:species_id>/breeds")
def list_species_breeds(species_id: int):
    species = _species_or_404(species_id)
    breeds = db.session.scalars(
        select(Breed).where(Breed.species_id == species.id).order_by(Breed.name)
    ).all()
    return jsonify([_serialize_breed(b) for b in breeds])


@bp.get("/breeds")
def list_breeds():
    stmt = select(Breed).order_by(Breed.name)
    species_id = int_arg("species_id")
    if species_id is not None:
        stmt = stmt.where(Breed.species_id == species_id)
    return jsonify([_serialize_breed(b) for b in db.session.scalars(stmt)])


@bp.get("/vaccines")
def list_vaccines():
    stmt = select(Vaccine).order_by(Vaccine.name)
    species_id = int_arg("species_id")
    if species_id is not None:
        stmt = stmt.where(
            or_(Vaccine.species_id == species_id, Vaccine.species_id.is_(None))
        )
    return jsonify([_serialize_vaccine(v) for v in db.session.scalars(stmt)])


@bp.get("/medications")
def list_medications():
    stmt = select(Medication).order_by(Medication.name)
    return jsonify([_serialize_medication(m) for m in db.session.scalars(stmt)])
