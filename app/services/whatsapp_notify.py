"""Automatic WhatsApp document sending with an outbox (audit + retry).

Flow: a create endpoint saves its document, then calls
``queue_document(db, doc_type, doc_id)``. That writes a ``whatsapp_outbox``
row and (unless disabled) sends in a background thread so billing is never
blocked by the Meta API. Failures stay in the outbox as ``failed`` with the
Meta error and can be retried from ``POST /api/whatsapp/outbox/<id>/retry``.
Delivery/read statuses arrive via the webhook in ``app/routers/whatsapp.py``.
"""

from __future__ import annotations

import os
import threading
from decimal import Decimal

from sqlalchemy.orm import joinedload

from app.db import SessionLocal
from app.models import Party, Payment, Purchase, Receipt, Sale, WhatsAppOutbox
from app.services.pdf_service import (
    generate_party_statement_pdf,
    generate_purchase_pdf,
    generate_sale_pdf,
    generate_voucher_pdf,
)
from app.services.whatsapp_service import (
    auto_send_enabled,
    is_configured,
    normalize_mobile,
    send_template_document,
    template_name_for,
)


def _money(value) -> str:
    return f"{Decimal(value or 0):,.2f}"


def _party_balance(db, party_id: int) -> Decimal:
    """Current ledger balance: opening + sales + payments - purchases - receipts."""
    from sqlalchemy import func

    party = db.get(Party, party_id)
    opening = Decimal(party.opening_balance or 0) if party else Decimal("0")
    def total(model, column):
        return Decimal(db.query(func.coalesce(func.sum(column), 0))
                       .filter(model.party_id == party_id).scalar() or 0)
    return (opening + total(Sale, Sale.net_total) + total(Payment, Payment.amount)
            - total(Purchase, Purchase.net_total) - total(Receipt, Receipt.amount))


def _load_document(db, doc_type: str, doc_id: int):
    """Return (party_id, party_name, mobile, pdf_path, body_params) or raise ValueError."""
    if doc_type == "sale":
        sale = (db.query(Sale).options(joinedload(Sale.items))
                .filter(Sale.id == doc_id).first())
        if not sale:
            raise ValueError("Sale bill not found")
        balance = _party_balance(db, sale.party_id)
        old_balance = float(balance - Decimal(sale.net_total or 0))
        pdf = generate_sale_pdf(sale, "rate_bill", old_balance=old_balance)
        return (sale.party_id, sale.party_name, sale.party_mobile, pdf,
                [sale.party_name, str(sale.bill_no), _money(sale.net_total)])
    if doc_type == "purchase":
        purchase = (db.query(Purchase).options(joinedload(Purchase.items))
                    .filter(Purchase.id == doc_id).first())
        if not purchase:
            raise ValueError("Purchase bill not found")
        pdf = generate_purchase_pdf(purchase)
        return (purchase.party_id, purchase.party_name, purchase.party_mobile, pdf,
                [purchase.party_name, str(purchase.bill_no), _money(purchase.net_total)])
    if doc_type in ("receipt", "payment"):
        model = Receipt if doc_type == "receipt" else Payment
        row = db.query(model).filter(model.id == doc_id).first()
        if not row:
            raise ValueError(f"{doc_type.title()} not found")
        party = db.get(Party, row.party_id)
        number = row.receipt_no if doc_type == "receipt" else row.payment_no
        doc_date = row.receipt_date if doc_type == "receipt" else row.payment_date
        title = "Receipt Voucher" if doc_type == "receipt" else "Payment Voucher"
        pdf = generate_voucher_pdf(title, number, doc_date, row.party_name,
                                   row.amount, row.payment_mode, row.remark)
        return (row.party_id, row.party_name, party.mobile if party else "", pdf,
                [row.party_name, str(number), _money(row.amount)])
    if doc_type == "party_statement":
        # doc_id is the party id for statements.
        from app.routers.reports import _build_party_statement_data

        party = db.get(Party, doc_id)
        if not party:
            raise ValueError("Party not found")
        data = _build_party_statement_data(doc_id, None, None)
        pdf = generate_party_statement_pdf(data)
        return (party.id, party.party_name, party.mobile, pdf,
                [party.party_name, "Account Statement", _money(_party_balance(db, party.id))])
    raise ValueError(f"Unknown document type '{doc_type}'")


def queue_document(db, doc_type: str, doc_id: int, *, force: bool = False) -> WhatsAppOutbox:
    """Record an outbox row for a saved document and start sending.

    Never raises: automatic sending must not fail the billing request.
    ``force=True`` is used by the manual WhatsApp buttons / retry.
    """
    row = WhatsAppOutbox(doc_type=doc_type, doc_id=doc_id,
                         template_name=template_name_for(doc_type), status="pending")
    try:
        party_id, party_name, mobile, _pdf, _params = _load_document(db, doc_type, doc_id)
        row.party_id, row.party_name, row.mobile = party_id, party_name, mobile or ""
        party = db.get(Party, party_id) if party_id else None
        if not force and not auto_send_enabled():
            row.status, row.error = "skipped", "Automatic WhatsApp sending is disabled (WHATSAPP_AUTO_SEND=0)"
        elif party is not None and not party.whatsapp_opt_in:
            row.status, row.error = "skipped", "Party has opted out of WhatsApp messages"
        elif not (mobile or "").strip():
            row.status, row.error = "skipped", "Party mobile number is missing"
        else:
            normalize_mobile(mobile)  # validate early; raises ValueError if bad
            if not is_configured():
                row.status, row.error = (
                    "skipped",
                    "WhatsApp is not configured (set WHATSAPP_TOKEN and WHATSAPP_PHONE_ID)",
                )
    except Exception as exc:  # noqa: BLE001 - record, never break billing
        row.status, row.error = "skipped", str(exc)
    db.add(row)
    db.commit()
    db.refresh(row)
    if row.status == "pending":
        if force:
            # Manual (re)send: the user is waiting, so send inline and
            # return the real outcome instead of "pending".
            process_outbox(row.id)
            db.refresh(row)
        else:
            _dispatch(row.id)
            db.refresh(row)
    return row


def _dispatch(outbox_id: int) -> None:
    if (os.environ.get("WHATSAPP_SEND_SYNC") or "").strip() == "1":
        process_outbox(outbox_id)
    else:
        threading.Thread(target=process_outbox, args=(outbox_id,), daemon=True).start()


def process_outbox(outbox_id: int) -> WhatsAppOutbox | None:
    """Attempt to send one outbox row. Safe to call again for retries."""
    with SessionLocal() as db:
        row = db.get(WhatsAppOutbox, outbox_id)
        if not row or row.status in ("sent", "delivered", "read"):
            return row
        row.attempts += 1
        row.status = "pending"
        db.commit()
        try:
            _party_id, _name, mobile, pdf, params = _load_document(db, row.doc_type, row.doc_id)
            result = send_template_document(mobile, pdf, row.template_name, params)
            row.status = "sent"
            row.message_id = result.get("message_id")
            row.media_id = result.get("media_id")
            row.mobile = result.get("to") or row.mobile
            row.error = ""
        except Exception as exc:  # noqa: BLE001 - stored for retry/audit
            row.status = "failed"
            row.error = str(exc)
        db.commit()
        db.refresh(row)
        return row


def retry_outbox(outbox_id: int) -> WhatsAppOutbox | None:
    with SessionLocal() as db:
        row = db.get(WhatsAppOutbox, outbox_id)
        if not row:
            return None
        if row.status == "skipped":
            # Re-check configuration/opt-in by re-queueing as pending.
            row.status, row.error = "pending", ""
            db.commit()
    return process_outbox(outbox_id)


def outbox_to_dict(row: WhatsAppOutbox) -> dict:
    return {
        "id": row.id,
        "doc_type": row.doc_type,
        "doc_id": row.doc_id,
        "party_id": row.party_id,
        "party_name": row.party_name,
        "mobile": row.mobile,
        "template_name": row.template_name,
        "status": row.status,
        "message_id": row.message_id,
        "media_id": row.media_id,
        "error": row.error,
        "attempts": row.attempts,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }
