from datetime import datetime, timedelta, timezone


def test_create_grooming_with_provider_and_utc(
    client, user_factory, pet_factory, auth_headers, provider_factory
):
    user = user_factory()
    pet = pet_factory(user)
    provider = provider_factory(name="Banho Feliz", service_type="Banho e tosa")

    response = client.post(
        f"/api/pets/{pet.id}/grooming",
        json={
            "provider_id": provider.id,
            "service_type": "  Banho e tosa higiênica  ",
            "service_date": "2026-11-10T14:30:00-03:00",
            "next_appointment_date": "2026-11-24",
        },
        headers=auth_headers(user),
    )
    assert response.status_code == 201
    body = response.get_json()
    assert body["service_type"] == "Banho e tosa higiênica"
    assert body["provider_name"] == "Banho Feliz"
    assert body["service_date"] == "2026-11-10T17:30:00+00:00"
    assert body["next_appointment_date"] == "2026-11-24"


def test_grooming_validations(client, user_factory, pet_factory, auth_headers):
    user = user_factory()
    pet = pet_factory(user)
    headers = auth_headers(user)
    url = f"/api/pets/{pet.id}/grooming"

    before_service = client.post(
        url,
        json={
            "service_type": "Banho",
            "service_date": "2026-11-10T10:00:00Z",
            "next_appointment_date": "2026-11-01",
        },
        headers=headers,
    )
    assert before_service.status_code == 422
    assert "próximo agendamento" in before_service.get_json()["error"]

    unknown_provider = client.post(
        url,
        json={"provider_id": 999999, "service_type": "Banho", "service_date": "2026-11-10T10:00:00Z"},
        headers=headers,
    )
    assert unknown_provider.status_code == 422
    assert unknown_provider.get_json()["error"] == "Prestador de serviço não encontrado."

    bad_date = client.post(
        url, json={"service_type": "Banho", "service_date": "ontem"}, headers=headers
    )
    assert bad_date.status_code == 422
    assert "service_date" in bad_date.get_json()["error"]


def test_grooming_partial_update_validates_final_values(
    client, user_factory, pet_factory, auth_headers
):
    user = user_factory()
    pet = pet_factory(user)
    headers = auth_headers(user)
    record = client.post(
        f"/api/pets/{pet.id}/grooming",
        json={"service_type": "Tosa", "service_date": "2026-11-10T10:00:00Z"},
        headers=headers,
    ).get_json()
    url = f"/api/pets/{pet.id}/grooming/{record['id']}"

    invalid = client.patch(url, json={"next_appointment_date": "2026-11-01"}, headers=headers)
    assert invalid.status_code == 422
    assert client.get(url, headers=headers).get_json()["next_appointment_date"] is None

    null_type = client.patch(url, json={"service_type": None}, headers=headers)
    assert null_type.status_code == 422

    valid = client.patch(url, json={"next_appointment_date": "2026-12-01"}, headers=headers)
    assert valid.status_code == 200
    assert valid.get_json()["next_appointment_date"] == "2026-12-01"
    assert valid.get_json()["service_type"] == "Tosa"


def test_grooming_list_idor_and_delete(client, user_factory, pet_factory, auth_headers):
    owner = user_factory()
    other = user_factory()
    pet = pet_factory(owner)
    headers = auth_headers(owner)

    for day in ("2026-10-01T10:00:00Z", "2026-11-01T10:00:00Z"):
        client.post(
            f"/api/pets/{pet.id}/grooming",
            json={"service_type": "Banho", "service_date": day},
            headers=headers,
        )

    listed = client.get(f"/api/pets/{pet.id}/grooming", headers=headers).get_json()
    assert [r["service_date"][:10] for r in listed] == ["2026-11-01", "2026-10-01"]

    record_id = listed[0]["id"]
    assert client.get(f"/api/pets/{pet.id}/grooming", headers=auth_headers(other)).status_code == 404
    assert (
        client.delete(f"/api/pets/{pet.id}/grooming/{record_id}", headers=auth_headers(other)).status_code
        == 404
    )

    assert client.delete(f"/api/pets/{pet.id}/grooming/{record_id}", headers=headers).status_code == 204
    missing = client.get(f"/api/pets/{pet.id}/grooming/{record_id}", headers=headers)
    assert missing.status_code == 404
    assert missing.get_json() == {"error": "Registro de banho e tosa não encontrado."}


def test_grooming_feeds_upcoming_appointments(client, user_factory, pet_factory, auth_headers):
    user = user_factory()
    pet = pet_factory(user)
    headers = auth_headers(user)
    today = datetime.now(timezone.utc).date()
    next_date = today + timedelta(days=3)

    client.post(
        f"/api/pets/{pet.id}/grooming",
        json={
            "service_type": "Banho",
            "service_date": f"{today.isoformat()}T09:00:00Z",
            "next_appointment_date": next_date.isoformat(),
        },
        headers=headers,
    )

    upcoming = client.get("/api/appointments/upcoming", headers=headers).get_json()
    assert [(a["type"], a["date"]) for a in upcoming] == [("grooming", next_date.isoformat())]
