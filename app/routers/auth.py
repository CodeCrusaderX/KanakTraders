"""Authentication routes for Kanak Traders."""

from __future__ import annotations

import hmac
import os

from flask import Blueprint, jsonify, request, session

from app.db import SessionLocal
from app.models import AppSetting

bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _get_credentials() -> tuple[str, str]:
    username = os.environ.get("APP_USERNAME", "admin")
    default_password = os.environ.get("APP_PASSWORD", "12345678")
    with SessionLocal() as db:
        setting = db.get(AppSetting, "app_password")
        password = setting.value if setting else default_password
    return username, password


@bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    expected_user, expected_pass = _get_credentials()
    username = str(data.get("username") or expected_user).strip()
    password = str(data.get("password") or "")

    if hmac.compare_digest(username, expected_user) and hmac.compare_digest(password, expected_pass):
        session["user"] = username
        session.permanent = True
        return jsonify({"authenticated": True, "username": username})

    return jsonify({"detail": "Invalid password"}), 401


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


@bp.post("/change-password")
def change_password():
    user = session.get("user")
    if not user:
        return jsonify({"detail": "Not authenticated"}), 401

    data = request.get_json(silent=True) or {}
    current_password = str(data.get("current_password") or "")
    new_password = str(data.get("new_password") or "")
    confirm_password = str(data.get("confirm_password") or "")

    _, expected_pass = _get_credentials()
    if not hmac.compare_digest(current_password, expected_pass):
        return jsonify({"detail": "Current password is incorrect"}), 400
    if not new_password:
        return jsonify({"detail": "New password cannot be empty"}), 400
    if not hmac.compare_digest(new_password, confirm_password):
        return jsonify({"detail": "New password and confirm password do not match"}), 400

    with SessionLocal() as db:
        setting = db.get(AppSetting, "app_password")
        if setting:
            setting.value = new_password
        else:
            db.add(AppSetting(key="app_password", value=new_password))
        db.commit()

    return jsonify({"ok": True, "message": "Password updated successfully"})
