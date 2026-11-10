import os
from uuid import uuid4
from urllib.parse import urlsplit

import pytest
from flask import jsonify
from flask_jwt_extended import create_access_token, jwt_required
from pydantic import BaseModel
from werkzeug.security import generate_password_hash

from app import create_app
from app.extensions import db
from app.models import Breed, Pet, Species, User
from app.validation import validate_json


class ValidationProbe(BaseModel):
    name: str


@pytest.fixture(scope="session")
def app():
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url or not database_url.startswith("postgresql"):
        raise RuntimeError(
            "Defina TEST_DATABASE_URL com a URL de um banco PostgreSQL de teste separado."
        )
    primary_url = os.getenv("DATABASE_URL")
    if primary_url:
        test_database = urlsplit(database_url)
        primary_database = urlsplit(primary_url)
        if (
            test_database.hostname == primary_database.hostname
            and (test_database.port or 5432) == (primary_database.port or 5432)
            and test_database.path == primary_database.path
        ):
            raise RuntimeError(
                "TEST_DATABASE_URL deve apontar para um banco diferente de DATABASE_URL."
            )

    application = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": database_url,
            "JWT_SECRET_KEY": "test-only-signing-key",
        }
    )

    @application.get("/api/test/protected")
    @jwt_required()
    def protected_test_route():
        return jsonify(status="ok")

    @application.post("/api/test/validation")
    def validation_test_route():
        data = validate_json(ValidationProbe)
        return jsonify(name=data.name)

    with application.app_context():
        db.create_all()

    yield application

    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def db_session(app):
    with app.app_context():
        connection = db.engine.connect()
        transaction = connection.begin()
        db.session.configure(
            bind=connection,
            join_transaction_mode="create_savepoint",
        )
        try:
            yield db.session
        finally:
            db.session.remove()
            transaction.rollback()
            connection.close()
            db.session.configure(bind=db.engine)


@pytest.fixture
def user_factory(db_session):
    def create_user(**overrides):
        password = overrides.pop("password", "test-password")
        unique_id = uuid4().hex
        user = User(
            name=overrides.pop("name", "Usuário de teste"),
            email=overrides.pop("email", f"{unique_id}@example.test"),
            password_hash=overrides.pop(
                "password_hash", generate_password_hash(password)
            ),
            phone=overrides.pop("phone", None),
            **overrides,
        )
        db_session.add(user)
        db_session.flush()
        return user

    return create_user


@pytest.fixture
def auth_headers(app):
    def create_headers(user):
        with app.app_context():
            token = create_access_token(identity=str(user.id))
        return {"Authorization": f"Bearer {token}"}

    return create_headers


@pytest.fixture
def pet_factory(db_session):
    def create_pet(user, **overrides):
        suffix = uuid4().hex
        breed_id = overrides.pop("breed_id", None)
        if breed_id is None:
            species = Species(name=f"Espécie teste {suffix}")
            db_session.add(species)
            db_session.flush()
            breed = Breed(species_id=species.id, name=f"Raça teste {suffix}")
            db_session.add(breed)
            db_session.flush()
            breed_id = breed.id

        pet = Pet(
            user_id=user.id,
            breed_id=breed_id,
            name=overrides.pop("name", f"Pet {suffix}"),
            gender=overrides.pop("gender", "M"),
            is_neutered=overrides.pop("is_neutered", False),
            **overrides,
        )
        db_session.add(pet)
        db_session.flush()
        return pet

    return create_pet
