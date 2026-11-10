import pytest
from sqlalchemy import select
from werkzeug.security import check_password_hash

from app.models import User


def test_register_creates_user_and_returns_token_without_password_hash(client, db_session):
    response = client.post(
        "/api/auth/register",
        json={
            "name": "Ana",
            "email": "  ANA@EXAMPLE.COM ",
            "password": "senha-segura-123",
            "phone": "11999999999",
        },
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["access_token"]
    assert data["user"]["email"] == "ana@example.com"
    assert data["user"]["name"] == "Ana"
    assert data["user"]["phone"] == "11999999999"
    assert "password_hash" not in data["user"]

    user = db_session.execute(
        select(User).where(User.email == "ana@example.com")
    ).scalar_one()
    assert check_password_hash(user.password_hash, "senha-segura-123")


def test_register_rejects_duplicate_email_case_insensitively(client):
    payload = {
        "name": "Ana",
        "email": "ana@example.com",
        "password": "senha-segura-123",
    }
    assert client.post("/api/auth/register", json=payload).status_code == 201

    duplicate = client.post(
        "/api/auth/register",
        json={**payload, "email": "ANA@EXAMPLE.COM"},
    )

    assert duplicate.status_code == 409
    assert set(duplicate.get_json()) == {"error"}


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        (
            {"name": "Ana", "email": "email-invalido", "password": "senha-segura"},
            "email",
        ),
        (
            {"name": "Ana", "email": "ana@example.com", "password": "curta"},
            "password",
        ),
    ],
)
def test_register_validates_email_and_password(client, payload, field):
    response = client.post("/api/auth/register", json=payload)

    assert response.status_code == 422
    assert set(response.get_json()) == {"error"}
    assert field in response.get_json()["error"]


def test_login_returns_user_and_token(client, user_factory):
    user = user_factory(email="ana@example.com", password="senha-segura-123")

    response = client.post(
        "/api/auth/login",
        json={"email": " ANA@EXAMPLE.COM ", "password": "senha-segura-123"},
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["access_token"]
    assert data["user"]["id"] == user.id
    assert "password_hash" not in data["user"]


def test_login_uses_same_error_for_wrong_password_and_unknown_email(client, user_factory):
    user_factory(email="ana@example.com", password="senha-segura-123")
    wrong_password = client.post(
        "/api/auth/login",
        json={"email": "ana@example.com", "password": "senha-errada"},
    )
    unknown_email = client.post(
        "/api/auth/login",
        json={"email": "inexistente@example.com", "password": "senha-errada"},
    )

    assert wrong_password.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_password.get_json() == unknown_email.get_json()


def test_me_returns_authenticated_user_without_password_hash(
    client, user_factory, auth_headers
):
    user = user_factory()

    response = client.get("/api/auth/me", headers=auth_headers(user))

    assert response.status_code == 200
    assert response.get_json()["id"] == user.id
    assert response.get_json()["email"] == user.email
    assert "password_hash" not in response.get_json()


@pytest.mark.parametrize("authorization", [None, "Bearer token-invalido"])
def test_me_rejects_missing_or_invalid_token(client, authorization):
    headers = {} if authorization is None else {"Authorization": authorization}

    response = client.get("/api/auth/me", headers=headers)

    assert response.status_code == 401
    assert set(response.get_json()) == {"error"}


def test_me_rejects_token_for_deleted_user(client, user_factory, auth_headers, db_session):
    user = user_factory()
    headers = auth_headers(user)
    db_session.delete(user)
    db_session.flush()

    response = client.get("/api/auth/me", headers=headers)

    assert response.status_code == 401
    assert set(response.get_json()) == {"error"}


def test_owned_pet_is_accessible_only_to_its_owner(
    client, user_factory, pet_factory, auth_headers
):
    owner = user_factory()
    other_user = user_factory()
    pet = pet_factory(owner)

    owner_response = client.get(
        f"/api/test/pets/{pet.id}",
        headers=auth_headers(owner),
    )
    other_response = client.get(
        f"/api/test/pets/{pet.id}",
        headers=auth_headers(other_user),
    )
    missing_response = client.get(
        "/api/test/pets/999999",
        headers=auth_headers(owner),
    )

    assert owner_response.status_code == 200
    assert owner_response.get_json()["id"] == pet.id
    for response in (other_response, missing_response):
        assert response.status_code == 404
        assert set(response.get_json()) == {"error"}
