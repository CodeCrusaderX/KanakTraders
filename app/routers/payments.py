"""Payment Entry API blueprint."""

from __future__ import annotations

from datetime import date

from flask import Blueprint, jsonify, request, send_file
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError

from app.models import Party, Payment
from app.routers._helpers import ApiError, get_db_session, validate_body
from app.schemas import PaymentCreate, PaymentOut, PaymentUpdate
from app.services.pdf_service import generate_voucher_pdf
from app.services.whatsapp_notify import outbox_to_dict, queue_document

from app.utils import next_sequential_no

bp = Blueprint("payments", __name__, url_prefix="/api/payments")


@bp.get("/next-no")
def get_next_payment_no():
    db = get_db_session()
    return jsonify({"next_no": next_sequential_no(db, Payment, "payment_no")})


@bp.get("")
def list_payments():
    db = get_db_session()
    q = request.args.get("q")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")
    party_id = request.args.get("party_id", type=int)

    query = db.query(Payment)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(or_(Payment.payment_no.ilike(term), Payment.party_name.ilike(term)))
    if date_from:
        query = query.filter(Payment.payment_date >= date.fromisoformat(date_from))
    if date_to:
        query = query.filter(Payment.payment_date <= date.fromisoformat(date_to))
    if party_id:
        query = query.filter(Payment.party_id == party_id)
    rows = query.order_by(Payment.id.desc()).all()
    return jsonify([PaymentOut.model_validate(r).model_dump(mode="json") for r in rows])


@bp.get("/<int:payment_id>")
def get_payment(payment_id: int):
    db = get_db_session()
    row = db.query(Payment).filter(Payment.id == payment_id).first()
    if not row:
        raise ApiError(404, "Payment not found")
    return jsonify(PaymentOut.model_validate(row).model_dump(mode="json"))


@bp.post("")
def create_payment():
    db = get_db_session()
    payload = validate_body(PaymentCreate)
    party = db.query(Party).filter(Party.id == payload.party_id).first()
    if not party:
        raise ApiError(404, "Selected party not found")
    data = payload.model_dump()
    data["payment_no"] = (payload.payment_no or "").strip() or next_sequential_no(db, Payment, "payment_no")
    row = Payment(**data)
    db.add(row)
    try:
        db.commit()
        db.refresh(row)
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, f"Payment No '{data['payment_no']}' already exists") from exc
    outbox = queue_document(db, "payment", row.id)
    body = PaymentOut.model_validate(row).model_dump(mode="json")
    body["whatsapp"] = outbox_to_dict(outbox)
    return jsonify(body), 201


@bp.put("/<int:payment_id>")
def update_payment(payment_id: int):
    db = get_db_session()
    row = db.query(Payment).filter(Payment.id == payment_id).first()
    if not row:
        raise ApiError(404, "Payment not found")
    payload = validate_body(PaymentUpdate)
    for field, value in payload.model_dump().items():
        setattr(row, field, value)
    try:
        db.commit()
        db.refresh(row)
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, f"Payment No '{payload.payment_no}' already exists") from exc
    return jsonify(PaymentOut.model_validate(row).model_dump(mode="json"))


@bp.delete("/<int:payment_id>")
def delete_payment(payment_id: int):
    db = get_db_session()
    row = db.query(Payment).filter(Payment.id == payment_id).first()
    if not row:
        raise ApiError(404, "Payment not found")
    db.delete(row)
    db.commit()
    return "", 204


@bp.get("/<int:payment_id>/pdf")
def download_payment_pdf(payment_id: int):
    db = get_db_session()
    row = db.query(Payment).filter(Payment.id == payment_id).first()
    if not row:
        raise ApiError(404, "Payment not found")
    pdf_path = generate_voucher_pdf(
        "Payment Voucher",
        row.payment_no,
        row.payment_date,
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


@bp.post("/<int:payment_id>/send-whatsapp")
def send_payment_whatsapp(payment_id: int):
    db = get_db_session()
    row = db.query(Payment).filter(Payment.id == payment_id).first()
    if not row:
        raise ApiError(404, "Payment not found")
    party = db.get(Party, row.party_id)
    if not party or not (party.mobile or "").strip():
        raise ApiError(400, "Party mobile number is missing")
    outbox = queue_document(db, "payment", payment_id, force=True)
    result = outbox_to_dict(outbox)
    result.update({"ok": outbox.status in ("pending", "sent", "delivered", "read"), "to": outbox.mobile})
    return result
