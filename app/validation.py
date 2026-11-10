from typing import TypeVar

from flask import request
from pydantic import BaseModel

Schema = TypeVar("Schema", bound=BaseModel)


class InvalidJSONError(ValueError):
    pass


def validate_json(schema: type[Schema]) -> Schema:
    payload = request.get_json(silent=True)
    if payload is None:
        raise InvalidJSONError("Envie um corpo JSON válido.")
    return schema.model_validate(payload)
