"""Shared Flask helpers for request validation, DB session lifecycle, and API errors."""

from __future__ import annotations

from typing import Type, TypeVar

from flask import g, request
from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.db import SessionLocal

T = TypeVar("T", bound=BaseModel)


class ApiError(Exception):
    """HTTP error raised by route handlers to return JSON {"detail": ...}."""

    def __init__(self, status_code: int, detail: object) -> None:
        super().__init__(str(detail))
        self.status_code = status_code
        self.detail = detail


def get_db_session() -> Session:
    """Return the per-request SQLAlchemy Session stored on flask.g."""
    if "db" not in g:
        g.db = SessionLocal()
    return g.db


def validate_body(schema_cls: Type[T]) -> T:
    """Parse and validate JSON request body with a Pydantic model, raising 422 on error."""
    raw = request.get_json(silent=True)
    if raw is None:
        raw = {}
    try:
        return schema_cls.model_validate(raw)
    except ValidationError as exc:
        raise ApiError(422, exc.errors(include_url=False)) from exc
