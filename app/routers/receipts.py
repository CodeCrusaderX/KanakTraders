"""Receipt Entry API blueprint."""

from __future__ import annotations

from datetime import date

from flask import Blueprint, jsonify, request, send_file
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError

from app.models import Party, Receipt
from app.routers._helpers import ApiError, get_db_session, validate_body
from app.schemas import ReceiptCreate, ReceiptOut, ReceiptUpdate
from app.services.pdf_service import generate_voucher_pdf

from app.utils import next_sequential_no

bp = Blueprint("receipts", __name__, url_prefix="/api/receipts")


@bp.get("/next-no")
def get_next_receipt_no():
    db = get_db_session()
    last_row = db.query(Receipt).order_by(Receipt.id.desc()).first()
    next_num = (last_row.id + 1) if last_row else 1
    return jsonify({"next_no": f"REC-{next_num:04d}"})


@bp.get("")
def list_receipts():
    db = get_db_session()
    q = request.args.get("q")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")
    party_id = request.args.get("party_id", type=int)

    query = db.query(Receipt)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(or_(Receipt.receipt_no.ilike(term), Receipt.party_name.ilike(term)))
    if date_from:
        query = query.filter(Receipt.receipt_date >= date.fromisoformat(date_from))
    if date_to:
        query = query.filter(Receipt.receipt_date <= date.fromisoformat(date_to))
    if party_id:
        query = query.filter(Receipt.party_id == party_id)
    rows = query.order_by(Receipt.id.desc()).all()
    return jsonify([ReceiptOut.model_validate(r).model_dump(mode="json") for r in rows])


@bp.get("/<int:receipt_id>")
def get_receipt(receipt_id: int):
    db = get_db_session()
    row = db.query(Receipt).filter(Receipt.id == receipt_id).first()
    if not row:
        raise ApiError(404, "Receipt not found")
    return jsonify(ReceiptOut.model_validate(row).model_dump(mode="json"))


@bp.post("")
def create_receipt():
    db = get_db_session()
    payload = validate_body(ReceiptCreate)
    party = db.query(Party).filter(Party.id == payload.party_id).first()
    if not party:
        raise ApiError(404, "Selected party not found")
    data = payload.model_dump()
    data["receipt_no"] = (payload.receipt_no or "").strip() or next_sequential_no(db, Receipt, "receipt_no")
    row = Receipt(**data)
    db.add(row)
    try:
        db.commit()
        db.refresh(row)
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, f"Receipt No '{data['receipt_no']}' already exists") from exc
    return jsonify(ReceiptOut.model_validate(row).model_dump(mode="json")), 201


@bp.put("/<int:receipt_id>")
def update_receipt(receipt_id: int):
    db = get_db_session()
    row = db.query(Receipt).filter(Receipt.id == receipt_id).first()
    if not row:
        raise ApiError(404, "Receipt not found")
    payload = validate_body(ReceiptUpdate)
    for field, value in payload.model_dump().items():
        setattr(row, field, value)
    try:
        db.commit()
        db.refresh(row)
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, f"Receipt No '{payload.receipt_no}' already exists") from exc
    return jsonify(ReceiptOut.model_validate(row).model_dump(mode="json"))


@bp.delete("/<int:receipt_id>")
def delete_receipt(receipt_id: int):
    db = get_db_session()
    row = db.query(Receipt).filter(Receipt.id == receipt_id).first()
    if not row:
        raise ApiError(404, "Receipt not found")
    db.delete(row)
    db.commit()
    return "", 204


@bp.get("/<int:receipt_id>/pdf")
def download_receipt_pdf(receipt_id: int):
    db = get_db_session()
    row = db.query(Receipt).filter(Receipt.id == receipt_id).first()
    if not row:
        raise ApiError(404, "Receipt not found")
    pdf_path = generate_voucher_pdf(
        "Receipt Voucher",
        row.receipt_no,
        row.receipt_date,
        row.party_name,
        row.amount,
        row.payment_mode,
        row.remark,
    )
    return send_file(
        str(pdf_path),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=pdf_path.name,
    )
