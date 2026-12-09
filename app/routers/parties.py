"""Party Master API blueprint."""

from __future__ import annotations

from decimal import Decimal
from flask import Blueprint, jsonify, request
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError

from app.models import Party, Payment, Purchase, Receipt, Sale
from app.routers._helpers import ApiError, get_db_session, validate_body
from app.schemas import PartyCreate, PartyOut, PartyUpdate

bp = Blueprint("parties", __name__, url_prefix="/api/parties")


@bp.get("/next-code")
def get_next_party_code():
    db = get_db_session()
    last_party = db.query(Party).order_by(Party.id.desc()).first()
    next_num = (last_party.id + 1) if last_party else 1
    return jsonify({"next_code": f"PTY-{next_num:04d}"})


@bp.get("")
def list_parties():
    db = get_db_session()
    q = request.args.get("q")
    query = db.query(Party)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Party.party_code.ilike(term),
                Party.party_name.ilike(term),
                Party.mobile.ilike(term),
                Party.city.ilike(term),
                Party.state.ilike(term),
                Party.city_state.ilike(term),
            )
        )
    rows = query.order_by(Party.party_name.asc(), Party.id.asc()).all()
    return jsonify([PartyOut.model_validate(r).model_dump(mode="json") for r in rows])


@bp.get("/<int:party_id>")
def get_party(party_id: int):
    db = get_db_session()
    party = db.query(Party).filter(Party.id == party_id).first()
    if not party:
        raise ApiError(404, "Party not found")
    return jsonify(PartyOut.model_validate(party).model_dump(mode="json"))


def _sync_opening_fields(data: dict) -> None:
    """Keep opening_balance synced with opening_debit - opening_credit."""
    debit = Decimal(str(data.get("opening_debit") or 0))
    credit = Decimal(str(data.get("opening_credit") or 0))
    legacy_bal = Decimal(str(data.get("opening_balance") or 0))
    if debit == 0 and credit == 0 and legacy_bal != 0:
        if legacy_bal >= 0:
            debit = legacy_bal
            credit = Decimal("0.00")
        else:
            debit = Decimal("0.00")
            credit = abs(legacy_bal)
    data["opening_debit"] = debit
    data["opening_credit"] = credit
    data["opening_balance"] = debit - credit


@bp.post("")
def create_party():
    db = get_db_session()
    payload = validate_body(PartyCreate)
    data = payload.model_dump()
    _sync_opening_fields(data)
    existing_name = (
        db.query(Party)
        .filter(func.lower(Party.party_name) == data["party_name"].strip().lower())
        .first()
    )
    if existing_name:
        raise ApiError(409, f"Party '{data['party_name']}' already exists")
    if not data.get("party_code"):
        last_party = db.query(Party).order_by(Party.id.desc()).first()
        next_num = (last_party.id + 1) if last_party else 1
        data["party_code"] = f"PTY-{next_num:04d}"
    party = Party(**data)
    db.add(party)
    try:
        db.commit()
        db.refresh(party)
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, f"Party code '{data['party_code']}' already exists") from exc
    return jsonify(PartyOut.model_validate(party).model_dump(mode="json")), 201


@bp.put("/<int:party_id>")
def update_party(party_id: int):
    db = get_db_session()
    party = db.query(Party).filter(Party.id == party_id).first()
    if not party:
        raise ApiError(404, "Party not found")
    payload = validate_body(PartyUpdate)
    data = payload.model_dump()
    _sync_opening_fields(data)
    existing_name = (
        db.query(Party)
        .filter(func.lower(Party.party_name) == data["party_name"].strip().lower(), Party.id != party_id)
        .first()
    )
    if existing_name:
        raise ApiError(409, f"Party '{data['party_name']}' already exists")
    if not data.get("party_code"):
        data["party_code"] = party.party_code
    for field, value in data.items():
        setattr(party, field, value)
    try:
        db.commit()
        db.refresh(party)
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, f"Party code '{data['party_code']}' already exists") from exc
    return jsonify(PartyOut.model_validate(party).model_dump(mode="json"))


@bp.delete("/<int:party_id>")
def delete_party(party_id: int):
    db = get_db_session()
    party = db.query(Party).filter(Party.id == party_id).first()
    if not party:
        raise ApiError(404, "Party not found")
    try:
        db.delete(party)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, "Cannot delete party referenced in existing sales") from exc
    return "", 204


@bp.get("/<int:party_id>/balance")
def get_party_balance(party_id: int):
    db = get_db_session()
    party = db.query(Party).filter(Party.id == party_id).first()
    if not party:
        raise ApiError(404, "Party not found")

    opening = float(party.opening_debit or 0) - float(party.opening_credit or 0)
    sales_total = float(db.query(func.coalesce(func.sum(Sale.net_total), 0)).filter(Sale.party_id == party_id).scalar() or 0)
    receipts_total = float(db.query(func.coalesce(func.sum(Receipt.amount), 0)).filter(Receipt.party_id == party_id).scalar() or 0)
    purchases_total = float(db.query(func.coalesce(func.sum(Purchase.net_total), 0)).filter(Purchase.party_id == party_id).scalar() or 0)
    payments_total = float(db.query(func.coalesce(func.sum(Payment.amount), 0)).filter(Payment.party_id == party_id).scalar() or 0)

    balance = round(opening + sales_total - receipts_total - purchases_total + payments_total, 2)
    return jsonify({"party_id": party_id, "balance": balance})
