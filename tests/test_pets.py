from datetime import date, timedelta
import pytest
from flask_jwt_extended import create_access_token
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import Breed, Pet, Species, User, Vaccine, VaccineRecord


@pytest.fixture
def setup_pets_data(app):
    with app.app_context():
        user1 = User(
            name="Tutor 1",
            email="tutor1_pets@esnupi.com",
            password_hash=generate_password_hash("senha123"),
        )
        user2 = User(
            name="Tutor 2",
            email="tutor2_pets@esnupi.com",
            password_hash=generate_password_hash("senha123"),
        )
        species = Species(name="Canina Pets")
        db.session.add_all([user1, user2, species])
        db.session.flush()

        breed1 = Breed(name="Vira-lata", species_id=species.id)
        breed2 = Breed(name="Poodle", species_id=species.id)
        vaccine = Vaccine(name="Antirrábica", species_id=species.id)
        db.session.add_all([breed1, breed2, vaccine])
        db.session.flush()

        other_pet = Pet(
            user_id=user2.id,
            breed_id=breed1.id,
            name="Pet do Outro",
            gender="M",
            is_neutered=False,
        )
        db.session.add(other_pet)
        db.session.commit()

        token1 = create_access_token(identity=str(user1.id))
        token2 = create_access_token(identity=str(user2.id))

        return {
            "user1_id": user1.id,
            "user2_id": user2.id,
            "headers1": {"Authorization": f"Bearer {token1}"},
            "headers2": {"Authorization": f"Bearer {token2}"},
            "breed1_id": breed1.id,
            "breed2_id": breed2.id,
            "vaccine_id": vaccine.id,
            "other_pet_id": other_pet.id,
        }


def test_pets_requires_auth(client):
    assert client.get("/api/pets").status_code == 401
    assert client.post("/api/pets", json={}).status_code == 401
    assert client.get("/api/pets/1").status_code == 401
    assert client.put("/api/pets/1", json={}).status_code == 401
    assert client.delete("/api/pets/1").status_code == 401


def test_create_pet_success_and_ignores_body_user_id(client, setup_pets_data):
    data = setup_pets_data
    payload = {
        "user_id": data["user2_id"],  # Deve ser ignorado; usa sempre o token JWT
        "name": "  Bolinha  ",
        "breed_id": data["breed1_id"],
        "birth_date": "2022-05-10",
        "gender": "F",
        "is_neutered": True,
    }
    resp = client.post("/api/pets", json=payload, headers=data["headers1"])
    assert resp.status_code == 201

    body = resp.get_json()
    assert body["name"] == "Bolinha"
    assert body["user_id"] == data["user1_id"]
    assert body["breed_id"] == data["breed1_id"]
    assert body["breed_name"] == "Vira-lata"
    assert body["birth_date"] == "2022-05-10"
    assert body["gender"] == "F"
    assert body["is_neutered"] is True


def test_create_pet_validation_errors(client, setup_pets_data):
    data = setup_pets_data
    headers = data["headers1"]

    # Gênero inválido
    resp = client.post(
        "/api/pets",
        json={"name": "Rex", "breed_id": data["breed1_id"], "gender": "X"},
        headers=headers,
    )
    assert resp.status_code == 422

    # Nome vazio ou apenas espaços
    resp = client.post(
        "/api/pets",
        json={"name": "   ", "breed_id": data["breed1_id"], "gender": "M"},
        headers=headers,
    )
    assert resp.status_code == 422

    # Data de nascimento no futuro
    future_date = (date.today() + timedelta(days=5)).isoformat()
    resp = client.post(
        "/api/pets",
        json={
            "name": "Rex",
            "breed_id": data["breed1_id"],
            "gender": "M",
            "birth_date": future_date,
        },
        headers=headers,
    )
    assert resp.status_code == 422

    # Raça inexistente no banco
    resp = client.post(
        "/api/pets",
        json={"name": "Rex", "breed_id": 999999, "gender": "M"},
        headers=headers,
    )
    assert resp.status_code == 422
    assert resp.get_json()["error"] == "Raça não encontrada."


def test_list_pets_only_returns_logged_user_pets_ordered(client, setup_pets_data):
    data = setup_pets_data
    headers = data["headers1"]

    client.post(
        "/api/pets",
        json={"name": "Zeca", "breed_id": data["breed1_id"], "gender": "M"},
        headers=headers,
    )
    client.post(
        "/api/pets",
        json={"name": "Abel", "breed_id": data["breed1_id"], "gender": "M"},
        headers=headers,
    )

    resp = client.get("/api/pets", headers=headers)
    assert resp.status_code == 200
    pets = resp.get_json()
    assert len(pets) == 2
    assert [p["name"] for p in pets] == ["Abel", "Zeca"]


def test_get_update_delete_pet_and_idor_protection(client, app, setup_pets_data):
    data = setup_pets_data
    headers1 = data["headers1"]

    create_resp = client.post(
        "/api/pets",
        json={
            "name": "Thor",
            "breed_id": data["breed1_id"],
            "birth_date": "2021-01-01",
            "gender": "M",
        },
        headers=headers1,
    )
    pet_id = create_resp.get_json()["id"]

    # GET do próprio pet
    get_resp = client.get(f"/api/pets/{pet_id}", headers=headers1)
    assert get_resp.status_code == 200
    assert get_resp.get_json()["name"] == "Thor"

    # PATCH / PUT atualizando dados e limpando birth_date para null
    patch_resp = client.patch(
        f"/api/pets/{pet_id}",
        json={
            "name": "Thor Atualizado",
            "breed_id": data["breed2_id"],
            "birth_date": None,
            "is_neutered": True,
        },
        headers=headers1,
    )
    assert patch_resp.status_code == 200
    updated = patch_resp.get_json()
    assert updated["name"] == "Thor Atualizado"
    assert updated["breed_id"] == data["breed2_id"]
    assert updated["birth_date"] is None
    assert updated["is_neutered"] is True

    # Proteção IDOR: Usuário 1 tentando acessar/editar/deletar pet do Usuário 2
    other_id = data["other_pet_id"]
    assert client.get(f"/api/pets/{other_id}", headers=headers1).status_code == 404
    assert (
        client.put(
            f"/api/pets/{other_id}", json={"name": "Hack"}, headers=headers1
        ).status_code
        == 404
    )
    assert client.delete(f"/api/pets/{other_id}", headers=headers1).status_code == 404

    # Adicionar vacina para testar deleção em cascata
    client.post(
        f"/api/pets/{pet_id}/vaccines",
        json={
            "vaccine_id": data["vaccine_id"],
            "administered_date": "2026-01-10",
        },
        headers=headers1,
    )

    # Deletar próprio pet
    del_resp = client.delete(f"/api/pets/{pet_id}", headers=headers1)
    assert del_resp.status_code == 204
    assert client.get(f"/api/pets/{pet_id}", headers=headers1).status_code == 404

    with app.app_context():
        remaining_vaccines = db.session.query(VaccineRecord).filter_by(pet_id=pet_id).count()
        assert remaining_vaccines == 0
