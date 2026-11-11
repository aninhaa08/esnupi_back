from flask import Blueprint, jsonify
from flask_jwt_extended import create_access_token
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from ..auth import current_user, login_required
from ..extensions import db
from ..models import User
from ..schemas.auth import LoginSchema, RegisterSchema
from ..serializers import serialize_user
from ..validation import validate_json

bp = Blueprint("auth", __name__)


@bp.post("/auth/register")
def register():
    data = validate_json(RegisterSchema)
    existing_user = db.session.execute(
        select(User).where(User.email == data.email)
    ).scalar_one_or_none()
    if existing_user is not None:
        return jsonify(error="Este e-mail já está cadastrado."), 409

    user = User(
        name=data.name,
        email=data.email,
        password_hash=generate_password_hash(data.password),
        phone=data.phone,
    )
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="Este e-mail já está cadastrado."), 409

    access_token = create_access_token(identity=str(user.id))
    return jsonify(
        access_token=access_token,
        user=serialize_user(user),
    ), 201


@bp.post("/auth/login")
def login():
    data = validate_json(LoginSchema)
    user = db.session.execute(
        select(User).where(User.email == data.email)
    ).scalar_one_or_none()
    if user is None or not check_password_hash(user.password_hash, data.password):
        return jsonify(error="E-mail ou senha inválidos."), 401

    access_token = create_access_token(identity=str(user.id))
    return jsonify(
        access_token=access_token,
        user=serialize_user(user),
    )


@bp.get("/auth/me")
@login_required
def me():
    return jsonify(serialize_user(current_user()))
