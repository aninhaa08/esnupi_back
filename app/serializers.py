from app.models import User


def serialize_user(user: User) -> dict[str, int | str | None]:
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "phone": user.phone,
        "created_at": user.created_at.isoformat(),
    }
