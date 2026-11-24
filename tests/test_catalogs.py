from sqlalchemy import func, select

from app.extensions import db
from app.models import Breed, Medication, Species, Vaccine
from app.seed import BREEDS, MEDICATIONS, VACCINES, seed_catalogs


def _count(model):
    return db.session.scalar(select(func.count()).select_from(model))


def test_seed_populates_catalogs_and_is_idempotent(app):
    first = seed_catalogs()
    assert first["species"] == len(BREEDS)
    assert first["breeds"] == sum(len(names) for names in BREEDS.values())
    assert first["vaccines"] == len(VACCINES)
    assert first["medications"] == len(MEDICATIONS)

    second = seed_catalogs()
    assert second == {"species": 0, "breeds": 0, "vaccines": 0, "medications": 0}
    assert _count(Species) == len(BREEDS)
    assert _count(Breed) == first["breeds"]


def test_seed_cli_command(app):
    result = app.test_cli_runner().invoke(args=["seed"])
    assert result.exit_code == 0
    assert "Seed concluído" in result.output
    assert _count(Medication) == len(MEDICATIONS)


def test_catalogs_are_public_and_sorted(client):
    seed_catalogs()

    species = client.get("/api/species")
    assert species.status_code == 200
    names = [s["name"] for s in species.get_json()]
    assert names == sorted(names)
    assert {"Cachorro", "Gato"} <= set(names)

    medications = client.get("/api/medications")
    assert medications.status_code == 200
    body = medications.get_json()
    assert {"id", "name", "category"} <= set(body[0])


def test_breeds_by_species(client):
    seed_catalogs()
    cat = db.session.scalar(select(Species).where(Species.name == "Gato"))

    nested = client.get(f"/api/species/{cat.id}/breeds")
    assert nested.status_code == 200
    breeds = nested.get_json()
    assert breeds and all(b["species_id"] == cat.id for b in breeds)
    assert "Siamês" in {b["name"] for b in breeds}

    filtered = client.get(f"/api/breeds?species_id={cat.id}")
    assert filtered.get_json() == breeds

    assert len(client.get("/api/breeds").get_json()) == _count(Breed)


def test_breeds_errors(client):
    missing = client.get("/api/species/999999/breeds")
    assert missing.status_code == 404
    assert missing.get_json() == {"error": "Espécie não encontrada."}

    invalid = client.get("/api/breeds?species_id=abc")
    assert invalid.status_code == 422
    assert "species_id" in invalid.get_json()["error"]


def test_vaccines_filter_includes_general_vaccines(client):
    seed_catalogs()
    dog = db.session.scalar(select(Species).where(Species.name == "Cachorro"))

    response = client.get(f"/api/vaccines?species_id={dog.id}")
    assert response.status_code == 200
    vaccines = response.get_json()
    species_ids = {v["species_id"] for v in vaccines}
    assert species_ids == {dog.id, None}
    assert "Antirrábica" in {v["name"] for v in vaccines}
    assert "V5 (quíntupla felina)" not in {v["name"] for v in vaccines}

    assert len(client.get("/api/vaccines").get_json()) == _count(Vaccine)
