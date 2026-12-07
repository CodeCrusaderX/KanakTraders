"""Authentication routes for Kanak Traders."""

from __future__ import annotations

import hmac
import os

from flask import Blueprint, jsonify, request, session

bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _get_credentials() -> tuple[str, str]:
    username = os.environ.get("APP_USERNAME", "admin")
    password = os.environ.get("APP_PASSWORD", "admin123")
    return username, password


@bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username") or "").strip()
    password = str(data.get("password") or "")

    expected_user, expected_pass = _get_credentials()
    if hmac.compare_digest(username, expected_user) and hmac.compare_digest(password, expected_pass):
        session["user"] = username
        session.permanent = True
        return jsonify({"authenticated": True, "username": username})

    return jsonify({"detail": "Invalid username or password"}), 401


@bp.post("/logout")
def logout():
    session.clear()
    return jsonify({"authenticated": False})


@bp.get("/me")
def me():
    user = session.get("user")
    if not user:
        return jsonify({"authenticated": False, "detail": "Not authenticated"}), 401
    return jsonify({"authenticated": True, "username": user})
