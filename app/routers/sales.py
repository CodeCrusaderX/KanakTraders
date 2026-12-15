"""Sale Form API blueprint including Delivery Challan and Challan Rate PDFs."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from flask import Blueprint, jsonify, request, send_file
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from app.models import Item, Party, Sale, SaleItem
from app.routers._helpers import ApiError, get_db_session, validate_body
from app.schemas import SaleCreate, SaleOut, SaleUpdate
from app.services.pdf_service import generate_report_pdf, generate_sale_pdf
from app.services.whatsapp_service import (
    WhatsAppApiError,
    WhatsAppConfigError,
    send_rate_bill_pdf,
)

from app.utils import next_sequential_no

bp = Blueprint("sales", __name__, url_prefix="/api/sales")

VALID_SALE_PDF_MODES = {"delivery_challan", "challan_rate", "d_challan", "rate_bill"}


def _compute_totals(payload: SaleCreate | SaleUpdate) -> tuple[Decimal, Decimal, Decimal, list[SaleItem]]:
    total_qty = Decimal("0.000")
    sub_total = Decimal("0.00")
    line_models: list[SaleItem] = []

    for idx, line in enumerate(payload.items, start=1):
        amount = (line.qty * line.rate).quantize(Decimal("0.01"))
        total_qty += line.qty
        sub_total += amount
        line_models.append(
            SaleItem(
                s_no=idx,
                item_id=line.item_id,
                item_name=line.item_name,
                unit=line.unit,
                qty=line.qty,
                rate=line.rate,
                amount=amount,
            )
        )

    net_total = (sub_total + payload.adj_amount - payload.discount_amount + payload.other_charges).quantize(Decimal("0.01"))
    if net_total < 0:
        net_total = Decimal("0.00")
    return total_qty, sub_total, net_total, line_models


@bp.get("/next-bill-no")
def get_next_bill_no():
    db = get_db_session()
    return jsonify({"next_bill_no": next_sequential_no(db, Sale, "bill_no")})


@bp.get("")
def list_sales():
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

    query = db.query(Sale).options(joinedload(Sale.items))
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(or_(Sale.bill_no.ilike(term), Sale.party_name.ilike(term)))
    if date_from:
        query = query.filter(Sale.bill_date >= date.fromisoformat(date_from))
    if date_to:
        query = query.filter(Sale.bill_date <= date.fromisoformat(date_to))
    if party_id:
        query = query.filter(Sale.party_id == party_id)
    if report_mode in ("partywise", "datewisepartywise"):
        rows = query.order_by(Sale.party_name.asc(), Sale.bill_date.desc(), Sale.id.desc()).all()
    else:
        rows = query.order_by(Sale.bill_date.desc(), Sale.id.desc()).all()
    return jsonify([SaleOut.model_validate(r).model_dump(mode="json") for r in rows])


@bp.get("/report/pdf")
def download_sale_report_pdf():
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

    query = db.query(Sale)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(or_(Sale.bill_no.ilike(term), Sale.party_name.ilike(term)))
    if date_from:
        query = query.filter(Sale.bill_date >= date_from)
    if date_to:
        query = query.filter(Sale.bill_date <= date_to)
    party_name = None
    if party_id:
        query = query.filter(Sale.party_id == party_id)
        party_obj = db.query(Party).filter(Party.id == party_id).first()
        party_name = party_obj.name if party_obj else None
    if report_mode in ("partywise", "datewisepartywise"):
        rows = query.order_by(Sale.party_name.asc(), Sale.bill_date.desc(), Sale.id.desc()).all()
    else:
        rows = query.order_by(Sale.bill_date.desc(), Sale.id.desc()).all()
    pdf_path = generate_report_pdf(
        "Sale Report",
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


@bp.get("/<int:sale_id>")
def get_sale(sale_id: int):
    db = get_db_session()
    sale = db.query(Sale).options(joinedload(Sale.items)).filter(Sale.id == sale_id).first()
    if not sale:
        raise ApiError(404, "Sale bill not found")
    return jsonify(SaleOut.model_validate(sale).model_dump(mode="json"))


def _validate_party_and_items(db, payload: SaleCreate | SaleUpdate) -> Party:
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
def create_sale():
    db = get_db_session()
    payload = validate_body(SaleCreate)
    _validate_party_and_items(db, payload)

    bill_no = (payload.bill_no or "").strip() or next_sequential_no(db, Sale, "bill_no")
    total_qty, sub_total, net_total, line_models = _compute_totals(payload)
    sale = Sale(
        bill_no=bill_no,
        bill_date=payload.bill_date,
        party_id=payload.party_id,
        party_name=payload.party_name.strip(),
        party_address=payload.party_address.strip(),
        party_city=payload.party_city.strip(),
        party_state=payload.party_state.strip(),
        party_mobile=payload.party_mobile.strip(),
        party_gstin=payload.party_gstin.strip(),
        payment_mode=payload.payment_mode.strip(),
        remarks=payload.remarks.strip(),
        remark=(payload.remark or "").strip(),
        total_qty=total_qty,
        sub_total=sub_total,
        adj_amount=payload.adj_amount,
        discount_amount=payload.discount_amount,
        other_charges=payload.other_charges,
        net_total=net_total,
        items=line_models,
    )
    db.add(sale)
    try:
        db.commit()
        db.refresh(sale)
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, f"Bill No '{bill_no}' already exists") from exc
    created = db.query(Sale).options(joinedload(Sale.items)).filter(Sale.id == sale.id).first()
    return jsonify(SaleOut.model_validate(created).model_dump(mode="json")), 201


@bp.put("/<int:sale_id>")
def update_sale(sale_id: int):
    db = get_db_session()
    sale = db.query(Sale).options(joinedload(Sale.items)).filter(Sale.id == sale_id).first()
    if not sale:
        raise ApiError(404, "Sale bill not found")

    payload = validate_body(SaleUpdate)
    _validate_party_and_items(db, payload)
    total_qty, sub_total, net_total, line_models = _compute_totals(payload)
    sale.bill_no = payload.bill_no.strip()
    sale.bill_date = payload.bill_date
    sale.party_id = payload.party_id
    sale.party_name = payload.party_name.strip()
    sale.party_address = payload.party_address.strip()
    sale.party_city = payload.party_city.strip()
    sale.party_state = payload.party_state.strip()
    sale.party_mobile = payload.party_mobile.strip()
    sale.party_gstin = payload.party_gstin.strip()
    sale.payment_mode = payload.payment_mode.strip()
    sale.remarks = payload.remarks.strip()
    sale.remark = (payload.remark or "").strip()
    sale.total_qty = total_qty
    sale.sub_total = sub_total
    sale.adj_amount = payload.adj_amount
    sale.discount_amount = payload.discount_amount
    sale.other_charges = payload.other_charges
    sale.net_total = net_total

    sale.items.clear()
    db.flush()
    sale.items.extend(line_models)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, f"Bill No '{payload.bill_no}' already exists") from exc
    updated = db.query(Sale).options(joinedload(Sale.items)).filter(Sale.id == sale.id).first()
    return jsonify(SaleOut.model_validate(updated).model_dump(mode="json"))


@bp.delete("/<int:sale_id>")
def delete_sale(sale_id: int):
    db = get_db_session()
    sale = db.query(Sale).filter(Sale.id == sale_id).first()
    if not sale:
        raise ApiError(404, "Sale bill not found")
    db.delete(sale)
    db.commit()
    return "", 204


def _compute_old_balance(db, sale: Sale) -> float:
    from sqlalchemy import func
    from app.models import Payment, Purchase, Receipt

    party = db.query(Party).filter(Party.id == sale.party_id).first()
    opening = float(party.opening_balance or 0) if party else 0.0
    sales_total = float(
        db.query(func.coalesce(func.sum(Sale.net_total), 0))
        .filter(Sale.party_id == sale.party_id, Sale.id != sale.id)
        .scalar()
        or 0
    )
    receipts_total = float(db.query(func.coalesce(func.sum(Receipt.amount), 0)).filter(Receipt.party_id == sale.party_id).scalar() or 0)
    purchases_total = float(db.query(func.coalesce(func.sum(Purchase.net_total), 0)).filter(Purchase.party_id == sale.party_id).scalar() or 0)
    payments_total = float(db.query(func.coalesce(func.sum(Payment.amount), 0)).filter(Payment.party_id == sale.party_id).scalar() or 0)
    return round(opening + sales_total - receipts_total - purchases_total + payments_total, 2)


@bp.get("/<int:sale_id>/pdf/<string:mode>")
def download_sale_pdf(sale_id: int, mode: str):
    if mode not in VALID_SALE_PDF_MODES:
        raise ApiError(422, f"Invalid PDF mode '{mode}'")
    db = get_db_session()
    sale = db.query(Sale).options(joinedload(Sale.items)).filter(Sale.id == sale_id).first()
    if not sale:
        raise ApiError(404, "Sale bill not found")

    old_balance = _compute_old_balance(db, sale)
    pdf_path = generate_sale_pdf(sale, mode, old_balance=old_balance)
    return send_file(
        str(pdf_path),
        mimetype="application/pdf",
        as_attachment=False,
        download_name=pdf_path.name,
    )


@bp.post("/<int:sale_id>/send-whatsapp")
def send_sale_whatsapp(sale_id: int):
    db = get_db_session()
    sale = db.query(Sale).options(joinedload(Sale.items)).filter(Sale.id == sale_id).first()
    if not sale:
        raise ApiError(404, "Sale bill not found")
    if not (sale.party_mobile or "").strip():
        raise ApiError(400, "Party mobile number is missing on this sale bill")

    old_balance = _compute_old_balance(db, sale)
    pdf_path = generate_sale_pdf(sale, "rate_bill", old_balance=old_balance)

    try:
        result = send_rate_bill_pdf(sale.party_mobile, pdf_path, str(sale.bill_no))
    except (WhatsAppConfigError, ValueError) as exc:
        raise ApiError(400, str(exc)) from exc
    except WhatsAppApiError as exc:
        raise ApiError(502, str(exc)) from exc
    except Exception as exc:
        raise ApiError(502, f"Failed to send WhatsApp message: {exc}") from exc

    return {
        "ok": True,
        "bill_no": sale.bill_no,
        "to": result["to"],
        "media_id": result.get("media_id"),
        "message_id": result.get("message_id"),
    }


@bp.get("/next-bill-no")
def get_next_sale_bill_no():
    db = get_db_session()
    return {"next_bill_no": next_sequential_no(db, Sale, Sale.bill_no)}
