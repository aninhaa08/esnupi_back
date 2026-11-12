from datetime import date, timedelta


def _post_weight(client, pet_id, headers, weight, day):
    return client.post(
        f"/api/pets/{pet_id}/weights",
        json={"weight_kg": weight, "measurement_date": day},
        headers=headers,
    )


def test_weight_crud_returns_weight_as_string(client, user_factory, pet_factory, auth_headers):
    user = user_factory()
    pet = pet_factory(user)
    headers = auth_headers(user)

    created = _post_weight(client, pet.id, headers, 12.5, "2026-03-01")
    assert created.status_code == 201
    body = created.get_json()
    assert body["weight_kg"] == "12.50"
    assert body["measurement_date"] == "2026-03-01"

    from_string = _post_weight(client, pet.id, headers, "8", "2026-01-01")
    assert from_string.get_json()["weight_kg"] == "8.00"

    url = f"/api/pets/{pet.id}/weights/{body['id']}"
    updated = client.patch(url, json={"weight_kg": "13.05"}, headers=headers)
    assert updated.status_code == 200
    assert updated.get_json()["weight_kg"] == "13.05"
    assert updated.get_json()["measurement_date"] == "2026-03-01"

    listed = client.get(f"/api/pets/{pet.id}/weights", headers=headers).get_json()
    assert [w["measurement_date"] for w in listed] == ["2026-01-01", "2026-03-01"]

    assert client.delete(url, headers=headers).status_code == 204
    missing = client.get(url, headers=headers)
    assert missing.status_code == 404
    assert missing.get_json() == {"error": "Registro de peso não encontrado."}


def test_weight_validation(client, user_factory, pet_factory, auth_headers):
    user = user_factory()
    pet = pet_factory(user)
    headers = auth_headers(user)
    tomorrow = (date.today() + timedelta(days=1)).isoformat()

    cases = [
        ({"weight_kg": 0, "measurement_date": "2026-01-01"}, "maior que 0"),
        ({"weight_kg": -3, "measurement_date": "2026-01-01"}, "maior que 0"),
        ({"weight_kg": "1.234", "measurement_date": "2026-01-01"}, "casas decimais"),
        ({"weight_kg": "abc", "measurement_date": "2026-01-01"}, "deve ser um número"),
        ({"weight_kg": 5, "measurement_date": tomorrow}, "no futuro"),
        ({"weight_kg": 5, "measurement_date": "01/02/2026"}, "AAAA-MM-DD"),
        ({"measurement_date": "2026-01-01"}, "weight_kg"),
    ]
    for payload, message in cases:
        response = client.post(f"/api/pets/{pet.id}/weights", json=payload, headers=headers)
        assert response.status_code == 422, payload
        assert message in response.get_json()["error"], (payload, response.get_json())

    weight = _post_weight(client, pet.id, headers, 5, "2026-01-01").get_json()
    null_weight = client.patch(
        f"/api/pets/{pet.id}/weights/{weight['id']}", json={"weight_kg": None}, headers=headers
    )
    assert null_weight.status_code == 422


def test_weight_chart(client, user_factory, pet_factory, auth_headers):
    user = user_factory()
    pet = pet_factory(user)
    headers = auth_headers(user)
    url = f"/api/pets/{pet.id}/weights/chart"

    empty = client.get(url, headers=headers).get_json()
    assert empty == {"pet_id": pet.id, "unit": "kg", "points": [], "summary": None}

    for weight, day in [("10.20", "2026-03-01"), ("9.50", "2026-01-01"), ("11", "2026-05-01")]:
        _post_weight(client, pet.id, headers, weight, day)

    chart = client.get(url, headers=headers).get_json()
    assert chart["points"] == [
        {"date": "2026-01-01", "weight_kg": "9.50"},
        {"date": "2026-03-01", "weight_kg": "10.20"},
        {"date": "2026-05-01", "weight_kg": "11.00"},
    ]
    assert chart["summary"] == {
        "first_kg": "9.50",
        "latest_kg": "11.00",
        "min_kg": "9.50",
        "max_kg": "11.00",
        "change_kg": "1.50",
        "count": 3,
    }

    ranged = client.get(f"{url}?from=2026-02-01&to=2026-04-30", headers=headers).get_json()
    assert [p["date"] for p in ranged["points"]] == ["2026-03-01"]

    inverted = client.get(f"{url}?from=2026-05-01&to=2026-01-01", headers=headers)
    assert inverted.status_code == 422

    bad_param = client.get(f"/api/pets/{pet.id}/weights?from=ontem", headers=headers)
    assert bad_param.status_code == 422
    assert "from" in bad_param.get_json()["error"]


def test_weight_idor(client, user_factory, pet_factory, auth_headers):
    owner = user_factory()
    pet = pet_factory(owner)
    weight = _post_weight(client, pet.id, auth_headers(owner), 5, "2026-01-01").get_json()

    other_headers = auth_headers(user_factory())
    assert client.get(f"/api/pets/{pet.id}/weights/chart", headers=other_headers).status_code == 404
    assert (
        client.delete(f"/api/pets/{pet.id}/weights/{weight['id']}", headers=other_headers).status_code
        == 404
    )
