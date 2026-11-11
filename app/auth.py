from functools import wraps
from typing import Callable, ParamSpec, TypeVar

from flask import abort, g
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request
from sqlalchemy import select

from .extensions import db
from .models import Pet, User

P = ParamSpec("P")
R = TypeVar("R")


def current_user() -> User:
    identity = get_jwt_identity()
    try:
        user_id = int(identity)
    except (TypeError, ValueError):
        abort(401, description="Usuário não autenticado.")
    if user_id < 1:
        abort(401, description="Usuário não autenticado.")

    user = getattr(g, "current_user", None)
    if user is not None and user.id == user_id:
        return user

    user = db.session.get(User, user_id)
    if user is None:
        abort(401, description="Usuário não autenticado.")
    g.current_user = user
    return user


def login_required(view: Callable[P, R]) -> Callable[P, R]:
    @wraps(view)
    def wrapped(*args: P.args, **kwargs: P.kwargs) -> R:
        verify_jwt_in_request()
        current_user()
        return view(*args, **kwargs)

    return wrapped


def get_owned_pet_or_404(pet_id: int) -> Pet:
    user = current_user()
    pet = db.session.execute(
        select(Pet).where(Pet.id == pet_id, Pet.user_id == user.id)
    ).scalar_one_or_none()
    if pet is None:
        abort(404, description="Pet não encontrado.")
    return pet
