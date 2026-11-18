import os
from uuid import uuid4
from urllib.parse import urlsplit

import pytest
from flask import jsonify
from flask_jwt_extended import create_access_token, jwt_required
from pydantic import BaseModel
from werkzeug.security import generate_password_hash

from app import create_app
from app.auth import get_owned_pet_or_404, login_required
from app.extensions import db
from app.models import Breed, Medication, Pet, ServiceProvider, Species, User, Vaccine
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
            "JWT_SECRET_KEY": "test-only-signing-key-with-at-least-32-bytes",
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

    @application.get("/api/test/pets/<int:pet_id>")
    @login_required
    def owned_pet_test_route(pet_id):
        pet = get_owned_pet_or_404(pet_id)
        return jsonify(id=pet.id, name=pet.name)

    with application.app_context():
        db.create_all()

    yield application

    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture(autouse=True)
def db_session(app):
    with app.app_context():
        def clear_tables():
            db.session.remove()
            for table in reversed(db.metadata.sorted_tables):
                db.session.execute(table.delete())
            db.session.commit()
            db.session.remove()

        clear_tables()
        try:
            yield db.session
        finally:
            clear_tables()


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


@pytest.fixture
def vaccine_factory(db_session):
    def create_vaccine(**overrides):
        vaccine = Vaccine(name=overrides.pop("name", f"Vacina {uuid4().hex}"), **overrides)
        db_session.add(vaccine)
        db_session.flush()
        return vaccine

    return create_vaccine


@pytest.fixture
def medication_factory(db_session):
    def create_medication(**overrides):
        medication = Medication(
            name=overrides.pop("name", f"Medicamento {uuid4().hex}"),
            **overrides,
        )
        db_session.add(medication)
        db_session.flush()
        return medication

    return create_medication


@pytest.fixture
def provider_factory(db_session):
    def create_provider(**overrides):
        provider = ServiceProvider(
            name=overrides.pop("name", f"Prestador {uuid4().hex}"),
            service_type=overrides.pop("service_type", "Pet shop"),
            **overrides,
        )
        db_session.add(provider)
        db_session.flush()
        return provider

    return create_provider
