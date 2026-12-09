"""Category Master API blueprint."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.models import Category, Item
from app.routers._helpers import ApiError, get_db_session, validate_body
from app.schemas import CategoryCreate, CategoryOut, CategoryUpdate

bp = Blueprint("categories", __name__, url_prefix="/api/categories")


@bp.get("")
def list_categories():
    db = get_db_session()
    q = request.args.get("q")
    query = db.query(Category)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(Category.category_name.ilike(term))
    rows = query.order_by(Category.category_name.asc(), Category.id.asc()).all()
    return jsonify([CategoryOut.model_validate(r).model_dump(mode="json") for r in rows])


@bp.get("/<int:category_id>")
def get_category(category_id: int):
    db = get_db_session()
    cat = db.query(Category).filter(Category.id == category_id).first()
    if not cat:
        raise ApiError(404, "Category not found")
    return jsonify(CategoryOut.model_validate(cat).model_dump(mode="json"))


@bp.post("")
def create_category():
    db = get_db_session()
    payload = validate_body(CategoryCreate)
    data = payload.model_dump()
    existing = (
        db.query(Category)
        .filter(func.lower(Category.category_name) == data["category_name"].strip().lower())
        .first()
    )
    if existing:
        raise ApiError(409, f"Category '{data['category_name']}' already exists")
    cat = Category(**data)
    db.add(cat)
    try:
        db.commit()
        db.refresh(cat)
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, f"Category '{data['category_name']}' already exists") from exc
    return jsonify(CategoryOut.model_validate(cat).model_dump(mode="json")), 201


@bp.put("/<int:category_id>")
def update_category(category_id: int):
    db = get_db_session()
    cat = db.query(Category).filter(Category.id == category_id).first()
    if not cat:
        raise ApiError(404, "Category not found")
    payload = validate_body(CategoryUpdate)
    data = payload.model_dump()
    existing = (
        db.query(Category)
        .filter(func.lower(Category.category_name) == data["category_name"].strip().lower(), Category.id != category_id)
        .first()
    )
    if existing:
        raise ApiError(409, f"Category '{data['category_name']}' already exists")
    for field, value in data.items():
        setattr(cat, field, value)
    try:
        db.commit()
        db.refresh(cat)
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, f"Category '{data['category_name']}' already exists") from exc
    return jsonify(CategoryOut.model_validate(cat).model_dump(mode="json"))


@bp.delete("/<int:category_id>")
def delete_category(category_id: int):
    db = get_db_session()
    cat = db.query(Category).filter(Category.id == category_id).first()
    if not cat:
        raise ApiError(404, "Category not found")
    in_use = db.query(Item).filter(Item.category_id == category_id).first()
    if in_use:
        raise ApiError(409, "Cannot delete category; it is used by existing items")
    db.delete(cat)
    db.commit()
    return jsonify({"deleted": True, "id": category_id})
