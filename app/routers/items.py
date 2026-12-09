"""Item Master API blueprint."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError

from app.models import Item
from app.routers._helpers import ApiError, get_db_session, validate_body
from app.schemas import ItemCreate, ItemOut, ItemUpdate

bp = Blueprint("items", __name__, url_prefix="/api/items")


def _item_out(item: Item) -> dict:
    out = ItemOut.model_validate(item).model_dump(mode="json")
    out["category_name"] = item.category.category_name if item.category else None
    return out


@bp.get("/next-code")
def get_next_item_code():
    db = get_db_session()
    last_item = db.query(Item).order_by(Item.id.desc()).first()
    next_num = (last_item.id + 1) if last_item else 1
    return jsonify({"next_code": f"ITM-{next_num:04d}"})


@bp.get("")
def list_items():
    db = get_db_session()
    q = request.args.get("q")
    query = db.query(Item)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(or_(Item.item_code.ilike(term), Item.item_name.ilike(term)))
    rows = query.order_by(Item.item_name.asc(), Item.id.asc()).all()
    return jsonify([_item_out(r) for r in rows])


@bp.get("/<int:item_id>")
def get_item(item_id: int):
    db = get_db_session()
    item = db.query(Item).filter(Item.id == item_id).first()
    if not item:
        raise ApiError(404, "Item not found")
    return jsonify(_item_out(item))


@bp.post("")
def create_item():
    db = get_db_session()
    payload = validate_body(ItemCreate)
    data = payload.model_dump()
    existing_name = (
        db.query(Item)
        .filter(func.lower(Item.item_name) == data["item_name"].strip().lower())
        .first()
    )
    if existing_name:
        raise ApiError(409, f"Item '{data['item_name']}' already exists")
    if not data.get("item_code"):
        last_item = db.query(Item).order_by(Item.id.desc()).first()
        next_num = (last_item.id + 1) if last_item else 1
        data["item_code"] = f"ITM-{next_num:04d}"
    item = Item(**data)
    db.add(item)
    try:
        db.commit()
        db.refresh(item)
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, f"Item code '{data['item_code']}' already exists") from exc
    return jsonify(_item_out(item)), 201


@bp.put("/<int:item_id>")
def update_item(item_id: int):
    db = get_db_session()
    item = db.query(Item).filter(Item.id == item_id).first()
    if not item:
        raise ApiError(404, "Item not found")
    payload = validate_body(ItemUpdate)
    data = payload.model_dump()
    existing_name = (
        db.query(Item)
        .filter(func.lower(Item.item_name) == data["item_name"].strip().lower(), Item.id != item_id)
        .first()
    )
    if existing_name:
        raise ApiError(409, f"Item '{data['item_name']}' already exists")
    if not data.get("item_code"):
        data["item_code"] = item.item_code
    for field, value in data.items():
        setattr(item, field, value)
    try:
        db.commit()
        db.refresh(item)
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, f"Item code '{data['item_code']}' already exists") from exc
    return jsonify(_item_out(item))


@bp.delete("/<int:item_id>")
def delete_item(item_id: int):
    db = get_db_session()
    item = db.query(Item).filter(Item.id == item_id).first()
    if not item:
        raise ApiError(404, "Item not found")
    try:
        db.delete(item)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, "Cannot delete item referenced in existing sales") from exc
    return "", 204
