import pytest
from flask_jwt_extended import create_access_token
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import Breed, Pet, ServiceProvider, Species, User, Vaccine


@pytest.fixture
def setup_vaccines_data(app):
    with app.app_context():
        user1 = User(
            name="Tutor Vacina 1",
            email="tutor1_vac@esnupi.com",
            password_hash=generate_password_hash("senha123"),
        )
        user2 = User(
            name="Tutor Vacina 2",
            email="tutor2_vac@esnupi.com",
            password_hash=generate_password_hash("senha123"),
        )
        dog_species = Species(name="Canina Vac")
        cat_species = Species(name="Felina Vac")
        db.session.add_all([user1, user2, dog_species, cat_species])
        db.session.flush()

        dog_breed = Breed(name="Labrador", species_id=dog_species.id)
        cat_breed = Breed(name="Siamês", species_id=cat_species.id)
        db.session.add_all([dog_breed, cat_breed])
        db.session.flush()

        # Vacina específica para cães, específica para gatos e vacina geral (species_id=None)
        dog_vaccine = Vaccine(name="V10 Canina", species_id=dog_species.id)
        cat_vaccine = Vaccine(name="V4 Felina", species_id=cat_species.id)
        general_vaccine = Vaccine(name="Antirrábica Geral", species_id=None)
        provider = ServiceProvider(name="Clínica PetCare", service_type="Veterinária")
        db.session.add_all([dog_vaccine, cat_vaccine, general_vaccine, provider])
        db.session.flush()

        dog_pet = Pet(
            user_id=user1.id,
            breed_id=dog_breed.id,
            name="Rex",
            gender="M",
            is_neutered=True,
        )
        other_user_pet = Pet(
            user_id=user2.id,
            breed_id=cat_breed.id,
            name="Mingau",
            gender="F",
            is_neutered=True,
        )
        db.session.add_all([dog_pet, other_user_pet])
        db.session.commit()

        token1 = create_access_token(identity=str(user1.id))
        token2 = create_access_token(identity=str(user2.id))

        return {
            "headers1": {"Authorization": f"Bearer {token1}"},
            "headers2": {"Authorization": f"Bearer {token2}"},
            "dog_pet_id": dog_pet.id,
            "other_pet_id": other_user_pet.id,
            "dog_vaccine_id": dog_vaccine.id,
            "cat_vaccine_id": cat_vaccine.id,
            "general_vaccine_id": general_vaccine.id,
            "provider_id": provider.id,
        }


def test_create_vaccine_record_success_specific_and_general(client, setup_vaccines_data):
    data = setup_vaccines_data
    pet_id = data["dog_pet_id"]
    headers = data["headers1"]

    # 1. Vacina específica da espécie do pet com provider e next_dose_date
    resp1 = client.post(
        f"/api/pets/{pet_id}/vaccines",
        json={
            "vaccine_id": data["dog_vaccine_id"],
            "provider_id": data["provider_id"],
            "administered_date": "2026-02-01",
            "next_dose_date": "2027-02-01",
        },
        headers=headers,
    )
    assert resp1.status_code == 201
    body1 = resp1.get_json()
    assert body1["vaccine_name"] == "V10 Canina"
    assert body1["provider_name"] == "Clínica PetCare"
    assert body1["administered_date"] == "2026-02-01"
    assert body1["next_dose_date"] == "2027-02-01"

    # 2. Vacina geral (species_id=None) sem campos opcionais
    resp2 = client.post(
        f"/api/pets/{pet_id}/vaccines",
        json={
            "vaccine_id": data["general_vaccine_id"],
            "administered_date": "2026-03-01",
        },
        headers=headers,
    )
    assert resp2.status_code == 201
    body2 = resp2.get_json()
    assert body2["vaccine_name"] == "Antirrábica Geral"
    assert body2["provider_id"] is None
    assert body2["next_dose_date"] is None


def test_vaccine_record_validations_species_dates_and_fks(client, setup_vaccines_data):
    data = setup_vaccines_data
    pet_id = data["dog_pet_id"]
    headers = data["headers1"]

    # Vacina incompatível com a espécie (tentando aplicar vacina felina em cão)
    resp = client.post(
        f"/api/pets/{pet_id}/vaccines",
        json={
            "vaccine_id": data["cat_vaccine_id"],
            "administered_date": "2026-02-01",
        },
        headers=headers,
    )
    assert resp.status_code == 422
    assert resp.get_json()["error"] == "Vacina incompatível com a espécie do pet."

    # next_dose_date anterior a administered_date
    resp = client.post(
        f"/api/pets/{pet_id}/vaccines",
        json={
            "vaccine_id": data["dog_vaccine_id"],
            "administered_date": "2026-05-10",
            "next_dose_date": "2026-05-09",
        },
        headers=headers,
    )
    assert resp.status_code == 422

    # vaccine_id inexistente
    resp = client.post(
        f"/api/pets/{pet_id}/vaccines",
        json={"vaccine_id": 999999, "administered_date": "2026-02-01"},
        headers=headers,
    )
    assert resp.status_code == 422
    assert resp.get_json()["error"] == "Vacina não encontrada."

    # provider_id inexistente
    resp = client.post(
        f"/api/pets/{pet_id}/vaccines",
        json={
            "vaccine_id": data["dog_vaccine_id"],
            "provider_id": 999999,
            "administered_date": "2026-02-01",
        },
        headers=headers,
    )
    assert resp.status_code == 422
    assert resp.get_json()["error"] == "Prestador de serviço não encontrado."


def test_list_get_update_delete_and_idor_vaccine_record(client, setup_vaccines_data):
    data = setup_vaccines_data
    pet_id = data["dog_pet_id"]
    other_pet_id = data["other_pet_id"]
    headers1 = data["headers1"]
    headers2 = data["headers2"]

    r1 = client.post(
        f"/api/pets/{pet_id}/vaccines",
        json={
            "vaccine_id": data["dog_vaccine_id"],
            "provider_id": data["provider_id"],
            "administered_date": "2026-01-10",
            "next_dose_date": "2027-01-10",
        },
        headers=headers1,
    )
    rec_id = r1.get_json()["id"]

    # Listagem
    list_resp = client.get(f"/api/pets/{pet_id}/vaccines", headers=headers1)
    assert list_resp.status_code == 200
    assert len(list_resp.get_json()) == 1

    # Atualização limpando provider_id e next_dose_date para None
    upd_resp = client.patch(
        f"/api/pets/{pet_id}/vaccines/{rec_id}",
        json={"provider_id": None, "next_dose_date": None},
        headers=headers1,
    )
    assert upd_resp.status_code == 200
    assert upd_resp.get_json()["provider_id"] is None
    assert upd_resp.get_json()["next_dose_date"] is None

    # Atualização com data incoerente em relação ao banco
    bad_upd = client.patch(
        f"/api/pets/{pet_id}/vaccines/{rec_id}",
        json={"next_dose_date": "2025-12-31"},
        headers=headers1,
    )
    assert bad_upd.status_code == 422

    # Proteção de posse de pet e IDOR entre sub-recursos
    assert client.get(f"/api/pets/{other_pet_id}/vaccines", headers=headers1).status_code == 404
    assert client.get(f"/api/pets/{other_pet_id}/vaccines/{rec_id}", headers=headers2).status_code == 404

    # Deleção
    del_resp = client.delete(f"/api/pets/{pet_id}/vaccines/{rec_id}", headers=headers1)
    assert del_resp.status_code == 204
    assert client.get(f"/api/pets/{pet_id}/vaccines/{rec_id}", headers=headers1).status_code == 404
