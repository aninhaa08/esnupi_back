from datetime import date
from typing import NoReturn, Optional, TypeVar
from flask import abort, jsonify, make_response, request
from pydantic import BaseModel, ValidationError

M = TypeVar("M", bound=BaseModel)

def api_error(status: int, message: str, details: Optional[list] = None) -> NoReturn:
    body: dict = {"error": message}
    if details:
        body["details"] = details
    abort(make_response(jsonify(body), status))


def parse_body(schema: type[M]) -> M:
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        api_error(422, "O corpo da requisição deve ser um objeto JSON.")
    try:
        return schema.model_validate(payload)
    except ValidationError as exc:
        details = [
            {
                "field": ".".join(str(part) for part in err["loc"]),
                "message": err["msg"].removeprefix("Value error, "),
            }
            for err in exc.errors()
        ]
        api_error(422, "Dados inválidos.", details)


def int_arg(name: str) -> Optional[int]:
    raw = request.args.get(name)
    if raw is None or raw == "":
        return None
    try:
        return int(raw)
    except ValueError:
        api_error(422, f"O parâmetro '{name}' deve ser um número inteiro.")


def date_arg(name: str) -> Optional[date]:
    raw = request.args.get(name)
    if not raw:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        api_error(422, f"O parâmetro '{name}' deve ser uma data no formato AAAA-MM-DD.")