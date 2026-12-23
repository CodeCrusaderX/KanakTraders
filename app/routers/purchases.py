"""Purchase Form & Purchase Report API blueprint."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from flask import Blueprint, jsonify, request, send_file
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from app.models import Item, Party, Purchase, PurchaseItem
from app.routers._helpers import ApiError, get_db_session, validate_body
from app.schemas import PurchaseCreate, PurchaseOut, PurchaseUpdate
from app.services.pdf_service import generate_purchase_pdf, generate_report_pdf
from app.services.whatsapp_notify import outbox_to_dict, queue_document

from app.utils import next_sequential_no

bp = Blueprint("purchases", __name__, url_prefix="/api/purchases")


def _compute_totals(payload: PurchaseCreate | PurchaseUpdate) -> tuple[Decimal, Decimal, Decimal, list[PurchaseItem]]:
    total_qty = Decimal("0.000")
    sub_total = Decimal("0.00")
    line_models: list[PurchaseItem] = []

    for idx, line in enumerate(payload.items, start=1):
        amount = (line.qty * line.rate).quantize(Decimal("0.01"))
        total_qty += line.qty
        sub_total += amount
        line_models.append(
            PurchaseItem(
                s_no=idx,
                item_id=line.item_id,
                item_name=line.item_name,
                qty=line.qty,
                rate=line.rate,
                amount=amount,
            )
        )

    net_total = (sub_total + payload.adj_amount).quantize(Decimal("0.01"))
    if net_total < 0:
        net_total = Decimal("0.00")
    return total_qty, sub_total, net_total, line_models


@bp.get("/next-bill-no")
def get_next_bill_no():
    db = get_db_session()
    return jsonify({"next_bill_no": next_sequential_no(db, Purchase, "bill_no")})


@bp.get("")
def list_purchases():
    db = get_db_session()
    q = request.args.get("q")
    report_mode = (request.args.get("report_mode") or "").lower()
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")
    party_id = request.args.get("party_id", type=int)

    if report_mode == "datewise":
        party_id = None
    elif report_mode == "partywise":
        date_from = None
        date_to = None

    query = db.query(Purchase).options(joinedload(Purchase.items))
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(or_(Purchase.bill_no.ilike(term), Purchase.party_name.ilike(term)))
    if date_from:
        query = query.filter(Purchase.bill_date >= date.fromisoformat(date_from))
    if date_to:
        query = query.filter(Purchase.bill_date <= date.fromisoformat(date_to))
    if party_id:
        query = query.filter(Purchase.party_id == party_id)
    if report_mode in ("partywise", "datewisepartywise"):
        rows = query.order_by(Purchase.party_name.asc(), Purchase.bill_date.desc(), Purchase.id.desc()).all()
    else:
        rows = query.order_by(Purchase.bill_date.desc(), Purchase.id.desc()).all()
    return jsonify([PurchaseOut.model_validate(r).model_dump(mode="json") for r in rows])


@bp.get("/report/pdf")
def download_purchase_report_pdf():
    db = get_db_session()
    q = request.args.get("q")
    report_mode = (request.args.get("report_mode") or "").lower() or None
    date_from_str = request.args.get("date_from")
    date_to_str = request.args.get("date_to")
    party_id = request.args.get("party_id", type=int)

    if report_mode == "datewise":
        party_id = None
    elif report_mode == "partywise":
        date_from_str = None
        date_to_str = None

    date_from = date.fromisoformat(date_from_str) if date_from_str else None
    date_to = date.fromisoformat(date_to_str) if date_to_str else None

    query = db.query(Purchase)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(or_(Purchase.bill_no.ilike(term), Purchase.party_name.ilike(term)))
    if date_from:
        query = query.filter(Purchase.bill_date >= date_from)
    if date_to:
        query = query.filter(Purchase.bill_date <= date_to)
    party_name = None
    if party_id:
        query = query.filter(Purchase.party_id == party_id)
        party_obj = db.query(Party).filter(Party.id == party_id).first()
        party_name = party_obj.party_name if party_obj else None
    if report_mode in ("partywise", "datewisepartywise"):
        rows = query.order_by(Purchase.party_name.asc(), Purchase.bill_date.desc(), Purchase.id.desc()).all()
    else:
        rows = query.order_by(Purchase.bill_date.desc(), Purchase.id.desc()).all()
    pdf_path = generate_report_pdf(
        "Purchase Report",
        rows,
        date_from=date_from,
        date_to=date_to,
        report_mode=report_mode,
        party_name=party_name,
    )
    return send_file(
        str(pdf_path),
        mimetype="application/pdf",
        as_attachment=False,
        download_name=pdf_path.name,
    )


@bp.get("/<int:purchase_id>")
def get_purchase(purchase_id: int):
    db = get_db_session()
    purchase = db.query(Purchase).options(joinedload(Purchase.items)).filter(Purchase.id == purchase_id).first()
    if not purchase:
        raise ApiError(404, "Purchase bill not found")
    return jsonify(PurchaseOut.model_validate(purchase).model_dump(mode="json"))


def _validate_party_and_items(db, payload: PurchaseCreate | PurchaseUpdate) -> Party:
    party = db.query(Party).filter(Party.id == payload.party_id).first()
    if not party:
        name = (payload.party_name or "").strip() or str(payload.party_id)
        raise ApiError(400, f"No party found like '{name}'")
    for line in payload.items:
        item = db.query(Item).filter(Item.id == line.item_id).first() if line.item_id else None
        if not item:
            raise ApiError(400, f"No item found like '{line.item_name.strip()}'")
    return party


@bp.post("")
def create_purchase():
    db = get_db_session()
    payload = validate_body(PurchaseCreate)
    _validate_party_and_items(db, payload)

    bill_no = (payload.bill_no or "").strip() or next_sequential_no(db, Purchase, "bill_no")
    total_qty, sub_total, net_total, line_models = _compute_totals(payload)
    purchase = Purchase(
        bill_no=bill_no,
        bill_date=payload.bill_date,
        party_id=payload.party_id,
        party_name=payload.party_name.strip(),
        party_address=payload.party_address.strip(),
        party_city=payload.party_city.strip(),
        party_state=payload.party_state.strip(),
        party_mobile=payload.party_mobile.strip(),
        remarks=payload.remarks.strip(),
        remark=(payload.remark or "").strip(),
        total_qty=total_qty,
        sub_total=sub_total,
        adj_amount=payload.adj_amount,
        net_total=net_total,
        items=line_models,
    )
    db.add(purchase)
    try:
        db.commit()
        db.refresh(purchase)
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, f"Bill No '{bill_no}' already exists") from exc
    created = db.query(Purchase).options(joinedload(Purchase.items)).filter(Purchase.id == purchase.id).first()
    outbox = queue_document(db, "purchase", created.id)
    body = PurchaseOut.model_validate(created).model_dump(mode="json")
    body["whatsapp"] = outbox_to_dict(outbox)
    return jsonify(body), 201


@bp.put("/<int:purchase_id>")
def update_purchase(purchase_id: int):
    db = get_db_session()
    purchase = db.query(Purchase).options(joinedload(Purchase.items)).filter(Purchase.id == purchase_id).first()
    if not purchase:
        raise ApiError(404, "Purchase bill not found")

    payload = validate_body(PurchaseUpdate)
    _validate_party_and_items(db, payload)
    total_qty, sub_total, net_total, line_models = _compute_totals(payload)
    purchase.bill_no = payload.bill_no.strip()
    purchase.bill_date = payload.bill_date
    purchase.party_id = payload.party_id
    purchase.party_name = payload.party_name.strip()
    purchase.party_address = payload.party_address.strip()
    purchase.party_city = payload.party_city.strip()
    purchase.party_state = payload.party_state.strip()
    purchase.party_mobile = payload.party_mobile.strip()
    purchase.remarks = payload.remarks.strip()
    purchase.remark = (payload.remark or "").strip()
    purchase.total_qty = total_qty
    purchase.sub_total = sub_total
    purchase.adj_amount = payload.adj_amount
    purchase.net_total = net_total

    purchase.items.clear()
    db.flush()
    purchase.items.extend(line_models)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, f"Bill No '{payload.bill_no}' already exists") from exc
    updated = db.query(Purchase).options(joinedload(Purchase.items)).filter(Purchase.id == purchase.id).first()
    return jsonify(PurchaseOut.model_validate(updated).model_dump(mode="json"))


@bp.delete("/<int:purchase_id>")
def delete_purchase(purchase_id: int):
    db = get_db_session()
    purchase = db.query(Purchase).filter(Purchase.id == purchase_id).first()
    if not purchase:
        raise ApiError(404, "Purchase bill not found")
    db.delete(purchase)
    db.commit()
    return "", 204


@bp.get("/<int:purchase_id>/pdf")
def download_purchase_pdf(purchase_id: int):
    db = get_db_session()
    purchase = db.query(Purchase).options(joinedload(Purchase.items)).filter(Purchase.id == purchase_id).first()
    if not purchase:
        raise ApiError(404, "Purchase bill not found")
    pdf_path = generate_purchase_pdf(purchase)
    return send_file(
        str(pdf_path),
        mimetype="application/pdf",
        as_attachment=False,
        download_name=pdf_path.name,
    )


@bp.post("/<int:purchase_id>/send-whatsapp")
def send_purchase_whatsapp(purchase_id: int):
    db = get_db_session()
    purchase = db.query(Purchase).filter(Purchase.id == purchase_id).first()
    if not purchase:
        raise ApiError(404, "Purchase bill not found")
    if not (purchase.party_mobile or "").strip():
        raise ApiError(400, "Party mobile number is missing on this purchase bill")
    outbox = queue_document(db, "purchase", purchase_id, force=True)
    result = outbox_to_dict(outbox)
    result.update({"ok": outbox.status in ("pending", "sent", "delivered", "read"),
                   "bill_no": purchase.bill_no, "to": outbox.mobile})
    return result


@bp.get("/next-bill-no")
def get_next_purchase_bill_no():
    db = get_db_session()
    return {"next_bill_no": next_sequential_no(db, Purchase, Purchase.bill_no)}
