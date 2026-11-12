from flask import Flask, jsonify
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException

from .extensions import db, jwt
from .validation import InvalidJSONError


def _validation_message(error: ValidationError) -> str:
    first_error = error.errors(include_url=False)[0]
    location = ".".join(str(part) for part in first_error["loc"])
    field = location or "corpo"
    error_type = first_error["type"]
    context = first_error.get("ctx") or {}
    messages = {
        "missing": "é obrigatório",
        "string_type": "deve ser um texto válido",
        "string_too_short": f"deve ter pelo menos {context.get('min_length')} caracteres",
        "string_too_long": f"deve ter no máximo {context.get('max_length')} caracteres",
        "int_type": "deve ser um número inteiro",
        "int_parsing": "deve ser um número inteiro",
        "bool_type": "deve ser verdadeiro ou falso",
        "bool_parsing": "deve ser verdadeiro ou falso",
        "model_type": "deve ser um objeto JSON",
        "value_error": "não é válido",
        "extra_forbidden": "não é permitido",
        "date_type": "deve ser uma data no formato AAAA-MM-DD",
        "date_parsing": "deve ser uma data no formato AAAA-MM-DD",
        "date_from_datetime_parsing": "deve ser uma data no formato AAAA-MM-DD",
        "date_from_datetime_inexact": "deve ser uma data no formato AAAA-MM-DD",
        "datetime_type": "deve ser uma data e hora no formato ISO 8601",
        "datetime_parsing": "deve ser uma data e hora no formato ISO 8601",
        "datetime_from_date_parsing": "deve ser uma data e hora no formato ISO 8601",
        "decimal_type": "deve ser um número",
        "decimal_parsing": "deve ser um número",
        "greater_than": f"deve ser maior que {context.get('gt')}",
        "decimal_max_digits": f"deve ter no máximo {context.get('max_digits')} dígitos",
        "decimal_max_places": f"deve ter no máximo {context.get('decimal_places')} casas decimais",
    }
    if error_type == "value_error":
        message = str(context.get("error", "não é válido"))
    else:
        message = messages.get(error_type, "contém um valor inválido")
    return f"Campo '{field}' inválido: {message}."


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException):
        messages = {
            400: "Requisição inválida.",
            401: "Autenticação necessária.",
            403: "Acesso negado.",
            404: "Recurso não encontrado.",
            405: "Método HTTP não permitido.",
        }
        if error.description and error.description != type(error).description:
            message = error.description
        else:
            message = messages.get(error.code, "Requisição inválida.")
        return jsonify(error=message), error.code

    @app.errorhandler(ValidationError)
    def handle_validation_error(error: ValidationError):
        return jsonify(error=_validation_message(error)), 422

    @app.errorhandler(InvalidJSONError)
    def handle_invalid_json(error: InvalidJSONError):
        return jsonify(error=str(error)), 422

    @app.errorhandler(IntegrityError)
    def handle_integrity_error(error: IntegrityError):
        db.session.rollback()
        return jsonify(error="Conflito com dados já existentes ou inválidos."), 409

    @app.errorhandler(Exception)
    def handle_unexpected_error(error: Exception):
        db.session.rollback()
        app.logger.exception("Erro inesperado ao processar a requisição.")
        return jsonify(error="Erro interno do servidor."), 500

    @jwt.unauthorized_loader
    def handle_missing_token(_reason: str):
        return jsonify(error="Autenticação necessária."), 401

    @jwt.invalid_token_loader
    def handle_invalid_token(_reason: str):
        return jsonify(error="Token de autenticação inválido."), 401

    @jwt.expired_token_loader
    def handle_expired_token(_jwt_header, _jwt_payload):
        return jsonify(error="Token de autenticação expirado."), 401

    @jwt.needs_fresh_token_loader
    def handle_non_fresh_token(_jwt_header, _jwt_payload):
        return jsonify(error="Token de autenticação inválido."), 401

    @jwt.revoked_token_loader
    def handle_revoked_token(_jwt_header, _jwt_payload):
        return jsonify(error="Token de autenticação inválido."), 401

    @jwt.user_lookup_error_loader
    def handle_user_lookup_error(_jwt_header, _jwt_payload):
        return jsonify(error="Usuário não autenticado."), 401
