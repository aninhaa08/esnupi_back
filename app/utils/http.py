from datetime import date
from typing import NoReturn, Optional

from flask import abort, jsonify, make_response, request


def api_error(status: int, message: str) -> NoReturn:
    abort(make_response(jsonify(error=message), status))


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
