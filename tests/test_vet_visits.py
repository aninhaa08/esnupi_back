import pytest
from flask_jwt_extended import create_access_token
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import Breed, Pet, ServiceProvider, Species, User


@pytest.fixture
def setup_vet_visits_data(app):
    with app.app_context():
        user1 = User(
            name="Tutor Vet 1",
            email="tutor1_vet@esnupi.com",
            password_hash=generate_password_hash("senha123"),
        )
        user2 = User(
            name="Tutor Vet 2",
            email="tutor2_vet@esnupi.com",
            password_hash=generate_password_hash("senha123"),
        )
        species = Species(name="Canina Vet")
        db.session.add_all([user1, user2, species])
        db.session.flush()

        breed = Breed(name="Golden Retriever", species_id=species.id)
        provider = ServiceProvider(name="Hospital Vet 24h", service_type="Hospital")
        db.session.add_all([breed, provider])
        db.session.flush()

        pet1 = Pet(
            user_id=user1.id,
            breed_id=breed.id,
            name="Buddy",
            gender="M",
            is_neutered=True,
        )
        pet2 = Pet(
            user_id=user2.id,
            breed_id=breed.id,
            name="Mel",
            gender="F",
            is_neutered=False,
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
            "provider_id": provider.id,
        }


def test_create_vet_visit_iso_datetime_and_utc_normalization(client, setup_vet_visits_data):
    data = setup_vet_visits_data
    pet_id = data["pet1_id"]

    # Envia horário com offset -03:00 (14:30 -03:00 -> 17:30 UTC)
    resp = client.post(
        f"/api/pets/{pet_id}/vet-visits",
        json={
            "provider_id": data["provider_id"],
            "visit_date": "2026-11-10T14:30:00-03:00",
            "reason": "  Check-up anual  ",
            "diagnosis": "Animal em ótimas condições",
        },
        headers=data["headers1"],
    )
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["provider_id"] == data["provider_id"]
    assert body["provider_name"] == "Hospital Vet 24h"
    assert body["reason"] == "Check-up anual"
    assert body["diagnosis"] == "Animal em ótimas condições"
    assert body["visit_date"] == "2026-11-10T17:30:00+00:00"


def test_vet_visit_validations(client, setup_vet_visits_data):
    data = setup_vet_visits_data
    pet_id = data["pet1_id"]
    headers = data["headers1"]

    # Motivo (reason) em branco
    resp = client.post(
        f"/api/pets/{pet_id}/vet-visits",
        json={
            "visit_date": "2026-11-10T14:30:00Z",
            "reason": "   ",
        },
        headers=headers,
    )
    assert resp.status_code == 422

    # Prestador de serviço inexistente
    resp = client.post(
        f"/api/pets/{pet_id}/vet-visits",
        json={
            "provider_id": 999999,
            "visit_date": "2026-11-10T14:30:00Z",
            "reason": "Consulta de rotina",
        },
        headers=headers,
    )
    assert resp.status_code == 422
    assert resp.get_json()["error"] == "Prestador de serviço não encontrado."


def test_list_get_update_delete_and_idor_vet_visit(client, setup_vet_visits_data):
    data = setup_vet_visits_data
    pet1_id = data["pet1_id"]
    pet2_id = data["pet2_id"]
    headers1 = data["headers1"]
    headers2 = data["headers2"]

    create_resp = client.post(
        f"/api/pets/{pet1_id}/vet-visits",
        json={
            "provider_id": data["provider_id"],
            "visit_date": "2026-10-05T10:00:00Z",
            "reason": "Vômito",
            "diagnosis": "Gastrite leve",
        },
        headers=headers1,
    )
    visit_id = create_resp.get_json()["id"]

    # Listagem e detalhe
    assert client.get(f"/api/pets/{pet1_id}/vet-visits", headers=headers1).status_code == 200
    assert client.get(f"/api/pets/{pet1_id}/vet-visits/{visit_id}", headers=headers1).status_code == 200

    # Atualização limpando campos opcionais (provider_id e diagnosis) para None
    upd_resp = client.patch(
        f"/api/pets/{pet1_id}/vet-visits/{visit_id}",
        json={
            "provider_id": None,
            "reason": "Vômito após refeição",
            "diagnosis": None,
        },
        headers=headers1,
    )
    assert upd_resp.status_code == 200
    updated = upd_resp.get_json()
    assert updated["provider_id"] is None
    assert updated["reason"] == "Vômito após refeição"
    assert updated["diagnosis"] is None

    # Proteção contra acesso de outro tutor e IDOR
    assert client.get(f"/api/pets/{pet2_id}/vet-visits", headers=headers1).status_code == 404
    assert client.get(f"/api/pets/{pet2_id}/vet-visits/{visit_id}", headers=headers2).status_code == 404

    # Deleção
    del_resp = client.delete(f"/api/pets/{pet1_id}/vet-visits/{visit_id}", headers=headers1)
    assert del_resp.status_code == 204
    assert client.get(f"/api/pets/{pet1_id}/vet-visits/{visit_id}", headers=headers1).status_code == 404
