def test_not_found_error_format(client):
    response = client.get("/api/not-found")

    assert response.status_code == 404
    assert set(response.get_json()) == {"error"}


def test_method_not_allowed_error_format(client):
    response = client.post("/api/health")

    assert response.status_code == 405
    assert set(response.get_json()) == {"error"}


def test_missing_jwt_error_format(client):
    response = client.get("/api/test/protected")
    invalid_token = client.get(
        "/api/test/protected",
        headers={"Authorization": "Bearer token-invalido"},
    )

    assert response.status_code == 401
    assert set(response.get_json()) == {"error"}
    assert invalid_token.status_code == 401
    assert set(invalid_token.get_json()) == {"error"}


def test_invalid_json_and_pydantic_errors_return_422(client):
    missing_body = client.post("/api/test/validation")
    invalid_json = client.post(
        "/api/test/validation",
        data="{",
        content_type="application/json",
    )
    invalid_field = client.post("/api/test/validation", json={"name": 123})

    for response in (missing_body, invalid_json, invalid_field):
        assert response.status_code == 422
        assert set(response.get_json()) == {"error"}
    assert "name" in invalid_field.get_json()["error"]
    assert "deve ser um texto válido" in invalid_field.get_json()["error"]
