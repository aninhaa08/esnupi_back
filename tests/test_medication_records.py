import pytest
from flask_jwt_extended import create_access_token
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import Breed, Medication, Pet, Species, User


@pytest.fixture
def setup_medications_data(app):
    with app.app_context():
        user1 = User(
            name="Tutor Med 1",
            email="tutor1_med@esnupi.com",
            password_hash=generate_password_hash("senha123"),
        )
        user2 = User(
            name="Tutor Med 2",
            email="tutor2_med@esnupi.com",
            password_hash=generate_password_hash("senha123"),
        )
        species = Species(name="Canina Med")
        db.session.add_all([user1, user2, species])
        db.session.flush()

        breed = Breed(name="Beagle", species_id=species.id)
        med1 = Medication(name="Simparic", category="Antipulgas")
        med2 = Medication(name="Drontal", category="Vermífugo")
        db.session.add_all([breed, med1, med2])
        db.session.flush()

        pet1 = Pet(
            user_id=user1.id,
            breed_id=breed.id,
            name="Snoopy",
            gender="M",
            is_neutered=False,
        )
        pet2 = Pet(
            user_id=user2.id,
            breed_id=breed.id,
            name="Lola",
            gender="F",
            is_neutered=True,
        )
        db.session.add_all([pet1, pet2])
        db.session.commit()

        token1 = create_access_token(identity=str(user1.id))
        token2 = create_access_token(identity=str(user2.id))

        return {
            "headers1": {"Authorization": f"Bearer {token1}"},
            "headers2": {"Authorization": f"Bearer {token2}"},
            "pet1_id": pet1.id,
            "pet2_id": pet2.id,
            "med1_id": med1.id,
            "med2_id": med2.id,
        }


def test_create_medication_record_success(client, setup_medications_data):
    data = setup_medications_data
    pet_id = data["pet1_id"]

    resp = client.post(
        f"/api/pets/{pet_id}/medications",
        json={
            "medication_id": data["med1_id"],
            "dosage": "  1 comprimido de 20mg  ",
            "administration_date": "2026-03-01",
            "next_dose_date": "2026-04-01",
        },
        headers=data["headers1"],
    )
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["medication_id"] == data["med1_id"]
    assert body["medication_name"] == "Simparic"
    assert body["dosage"] == "1 comprimido de 20mg"
    assert body["administration_date"] == "2026-03-01"
    assert body["next_dose_date"] == "2026-04-01"


def test_medication_record_validations(client, setup_medications_data):
    data = setup_medications_data
    pet_id = data["pet1_id"]
    headers = data["headers1"]

    # Dosagem vazia ou só com espaços
    resp = client.post(
        f"/api/pets/{pet_id}/medications",
        json={
            "medication_id": data["med1_id"],
            "dosage": "   ",
            "administration_date": "2026-03-01",
        },
        headers=headers,
    )
    assert resp.status_code == 422

    # next_dose_date anterior a administration_date
    resp = client.post(
        f"/api/pets/{pet_id}/medications",
        json={
            "medication_id": data["med1_id"],
            "dosage": "1 comp",
            "administration_date": "2026-03-10",
            "next_dose_date": "2026-03-05",
        },
        headers=headers,
    )
    assert resp.status_code == 422

    # medication_id inexistente
    resp = client.post(
        f"/api/pets/{pet_id}/medications",
        json={
            "medication_id": 999999,
            "dosage": "1 comp",
            "administration_date": "2026-03-10",
        },
        headers=headers,
    )
    assert resp.status_code == 422
    assert resp.get_json()["error"] == "Medicamento não encontrado."


def test_list_get_update_delete_and_idor_medication_record(client, setup_medications_data):
    data = setup_medications_data
    pet1_id = data["pet1_id"]
    pet2_id = data["pet2_id"]
    headers1 = data["headers1"]
    headers2 = data["headers2"]

    create_resp = client.post(
        f"/api/pets/{pet1_id}/medications",
        json={
            "medication_id": data["med1_id"],
            "dosage": "10 ml",
            "administration_date": "2026-02-15",
            "next_dose_date": "2026-03-15",
        },
        headers=headers1,
    )
    rec_id = create_resp.get_json()["id"]

    # GET lista e detalhe
    assert client.get(f"/api/pets/{pet1_id}/medications", headers=headers1).status_code == 200
    get_resp = client.get(f"/api/pets/{pet1_id}/medications/{rec_id}", headers=headers1)
    assert get_resp.status_code == 200
    assert get_resp.get_json()["dosage"] == "10 ml"

    # PATCH atualizando medicamento, dosagem e limpando next_dose_date
    upd_resp = client.patch(
        f"/api/pets/{pet1_id}/medications/{rec_id}",
        json={
            "medication_id": data["med2_id"],
            "dosage": "2 comprimidos",
            "next_dose_date": None,
        },
        headers=headers1,
    )
    assert upd_resp.status_code == 200
    updated = upd_resp.get_json()
    assert updated["medication_id"] == data["med2_id"]
    assert updated["dosage"] == "2 comprimidos"
    assert updated["next_dose_date"] is None

    # Atualização com next_dose_date anterior à administration_date já salva
    bad_upd = client.patch(
        f"/api/pets/{pet1_id}/medications/{rec_id}",
        json={"next_dose_date": "2026-01-01"},
        headers=headers1,
    )
    assert bad_upd.status_code == 422

    # Proteção contra acesso por outro tutor e IDOR
    assert client.get(f"/api/pets/{pet2_id}/medications", headers=headers1).status_code == 404
    assert client.get(f"/api/pets/{pet2_id}/medications/{rec_id}", headers=headers2).status_code == 404

    # DELETE
    del_resp = client.delete(f"/api/pets/{pet1_id}/medications/{rec_id}", headers=headers1)
    assert del_resp.status_code == 204
    assert client.get(f"/api/pets/{pet1_id}/medications/{rec_id}", headers=headers1).status_code == 404
