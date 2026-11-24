def test_diet_crud(client, user_factory, pet_factory, auth_headers):
    user = user_factory()
    pet = pet_factory(user)
    headers = auth_headers(user)
    url = f"/api/pets/{pet.id}/diets"

    old = client.post(
        url,
        json={
            "food_description": "Ração filhote",
            "daily_amount": "200 g",
            "start_date": "2026-01-01",
            "end_date": "2026-06-30",
        },
        headers=headers,
    )
    assert old.status_code == 201
    assert old.get_json()["is_current"] is False

    current = client.post(
        url,
        json={"food_description": "  Ração adulto  ", "start_date": "2026-07-01"},
        headers=headers,
    )
    assert current.status_code == 201
    body = current.get_json()
    assert body["food_description"] == "Ração adulto"
    assert body["daily_amount"] is None
    assert body["end_date"] is None
    assert body["is_current"] is True

    listed = client.get(url, headers=headers).get_json()
    assert [d["start_date"] for d in listed] == ["2026-07-01", "2026-01-01"]

    diet_url = f"{url}/{body['id']}"
    updated = client.patch(
        diet_url, json={"daily_amount": "250 g", "end_date": "2026-12-31"}, headers=headers
    )
    assert updated.status_code == 200
    assert updated.get_json()["daily_amount"] == "250 g"
    assert updated.get_json()["is_current"] is False

    assert client.delete(diet_url, headers=headers).status_code == 204
    missing = client.get(diet_url, headers=headers)
    assert missing.status_code == 404
    assert missing.get_json() == {"error": "Dieta não encontrada."}


def test_diet_date_validation(client, user_factory, pet_factory, auth_headers):
    user = user_factory()
    pet = pet_factory(user)
    headers = auth_headers(user)
    url = f"/api/pets/{pet.id}/diets"

    invalid = client.post(
        url,
        json={"food_description": "Ração", "start_date": "2026-05-01", "end_date": "2026-04-01"},
        headers=headers,
    )
    assert invalid.status_code == 422
    assert invalid.get_json()["error"] == "A data de término não pode ser anterior à data de início."

    diet = client.post(
        url, json={"food_description": "Ração", "start_date": "2026-05-01"}, headers=headers
    ).get_json()

    partial = client.patch(f"{url}/{diet['id']}", json={"end_date": "2026-04-01"}, headers=headers)
    assert partial.status_code == 422
    assert client.get(f"{url}/{diet['id']}", headers=headers).get_json()["end_date"] is None

    null_start = client.patch(f"{url}/{diet['id']}", json={"start_date": None}, headers=headers)
    assert null_start.status_code == 422

    missing_field = client.post(url, json={"start_date": "2026-05-01"}, headers=headers)
    assert missing_field.status_code == 422
    assert "food_description" in missing_field.get_json()["error"]


def test_diet_idor(client, user_factory, pet_factory, auth_headers):
    owner = user_factory()
    pet = pet_factory(owner)
    diet = client.post(
        f"/api/pets/{pet.id}/diets",
        json={"food_description": "Ração", "start_date": "2026-05-01"},
        headers=auth_headers(owner),
    ).get_json()

    other_headers = auth_headers(user_factory())
    assert client.get(f"/api/pets/{pet.id}/diets", headers=other_headers).status_code == 404
    assert (
        client.patch(
            f"/api/pets/{pet.id}/diets/{diet['id']}", json={"daily_amount": "1 kg"}, headers=other_headers
        ).status_code
        == 404
    )
