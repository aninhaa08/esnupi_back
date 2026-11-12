from datetime import date

from app.extensions import db
from app.models import VaccineRecord


def test_requires_authentication(client):
    assert client.get("/api/service-providers").status_code == 401
    assert client.post("/api/service-providers", json={}).status_code == 401


def test_crud_service_provider(client, user_factory, auth_headers):
    headers = auth_headers(user_factory())

    created = client.post(
        "/api/service-providers",
        json={"name": "  Clínica Patas  ", "service_type": "Veterinário", "phone": "11 99999-0000"},
        headers=headers,
    )
    assert created.status_code == 201
    provider = created.get_json()
    assert provider["name"] == "Clínica Patas"
    provider_id = provider["id"]

    client.post(
        "/api/service-providers",
        json={"name": "Banho Feliz", "service_type": "Banho e tosa"},
        headers=headers,
    )

    listed = client.get("/api/service-providers", headers=headers).get_json()
    assert [p["name"] for p in listed] == ["Banho Feliz", "Clínica Patas"]

    filtered = client.get(
        "/api/service-providers?service_type=veterinário", headers=headers
    ).get_json()
    assert [p["id"] for p in filtered] == [provider_id]

    updated = client.patch(
        f"/api/service-providers/{provider_id}",
        json={"phone": None},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.get_json()["phone"] is None
    assert updated.get_json()["name"] == "Clínica Patas"

    assert client.delete(f"/api/service-providers/{provider_id}", headers=headers).status_code == 204
    missing = client.get(f"/api/service-providers/{provider_id}", headers=headers)
    assert missing.status_code == 404
    assert missing.get_json() == {"error": "Prestador de serviço não encontrado."}


def test_service_provider_validation(client, user_factory, auth_headers, provider_factory):
    headers = auth_headers(user_factory())

    blank = client.post(
        "/api/service-providers",
        json={"name": "   ", "service_type": "Pet shop"},
        headers=headers,
    )
    assert blank.status_code == 422

    provider = provider_factory()
    null_name = client.patch(
        f"/api/service-providers/{provider.id}", json={"name": None}, headers=headers
    )
    assert null_name.status_code == 422
    assert "name" in null_name.get_json()["error"]


def test_cannot_delete_provider_in_use(
    client, user_factory, auth_headers, pet_factory, vaccine_factory, provider_factory
):
    user = user_factory()
    pet = pet_factory(user)
    provider = provider_factory()
    db.session.add(
        VaccineRecord(
            pet_id=pet.id,
            vaccine_id=vaccine_factory().id,
            provider_id=provider.id,
            administered_date=date(2026, 1, 10),
        )
    )
    db.session.flush()

    response = client.delete(
        f"/api/service-providers/{provider.id}", headers=auth_headers(user)
    )
    assert response.status_code == 409
    assert "error" in response.get_json()
