from flask import Blueprint, jsonify, request
from sqlalchemy import select

from ..auth import login_required
from ..extensions import db
from ..models import ServiceProvider
from ..schemas.routine_schemas import (
    ServiceProviderCreateSchema,
    ServiceProviderUpdateSchema,
)
from ..validation import validate_json

bp = Blueprint("service_providers", __name__)


def _serialize_provider(p: ServiceProvider) -> dict:
    return {
        "id": p.id,
        "name": p.name,
        "service_type": p.service_type,
        "phone": p.phone,
    }


def _provider_or_404(provider_id: int) -> ServiceProvider | None:
    return db.session.get(ServiceProvider, provider_id)


@bp.get("/service-providers")
@login_required
def list_service_providers():
    stmt = select(ServiceProvider).order_by(ServiceProvider.name)
    service_type = (request.args.get("service_type") or "").strip()
    if service_type:
        stmt = stmt.where(ServiceProvider.service_type.ilike(service_type))
    providers = db.session.scalars(stmt).all()
    return jsonify([_serialize_provider(p) for p in providers]), 200


@bp.post("/service-providers")
@login_required
def create_service_provider():
    data = validate_json(ServiceProviderCreateSchema)
    provider = ServiceProvider(
        name=data.name,
        service_type=data.service_type,
        phone=data.phone or None,
    )
    db.session.add(provider)
    db.session.commit()
    return jsonify(_serialize_provider(provider)), 201


@bp.get("/service-providers/<int:provider_id>")
@login_required
def get_service_provider(provider_id: int):
    provider = _provider_or_404(provider_id)
    if provider is None:
        return jsonify(error="Prestador de serviço não encontrado."), 404
    return jsonify(_serialize_provider(provider)), 200


@bp.route("/service-providers/<int:provider_id>", methods=["PUT", "PATCH"])
@login_required
def update_service_provider(provider_id: int):
    provider = _provider_or_404(provider_id)
    if provider is None:
        return jsonify(error="Prestador de serviço não encontrado."), 404

    data = validate_json(ServiceProviderUpdateSchema)
    fields_set = data.model_fields_set
    if "name" in fields_set:
        provider.name = data.name
    if "service_type" in fields_set:
        provider.service_type = data.service_type
    if "phone" in fields_set:
        provider.phone = data.phone or None

    db.session.commit()
    return jsonify(_serialize_provider(provider)), 200


@bp.delete("/service-providers/<int:provider_id>")
@login_required
def delete_service_provider(provider_id: int):
    provider = _provider_or_404(provider_id)
    if provider is None:
        return jsonify(error="Prestador de serviço não encontrado."), 404

    db.session.delete(provider)
    db.session.commit()
    return "", 204
