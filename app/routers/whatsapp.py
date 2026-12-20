"""WhatsApp outbox API + Meta delivery-status webhook.

Webhook URL to register in the Meta app dashboard:
    https://<your-domain>/api/whatsapp/webhook
with the verify token from WHATSAPP_VERIFY_TOKEN, subscribed to "messages".
"""

from __future__ import annotations

import os

from flask import Blueprint, jsonify, request

from app.db import SessionLocal
from app.models import WhatsAppOutbox
from app.routers._helpers import ApiError, get_db_session
from app.services.whatsapp_notify import outbox_to_dict, queue_document, retry_outbox

bp = Blueprint("whatsapp", __name__, url_prefix="/api/whatsapp")


@bp.get("/outbox")
def list_outbox():
    db = get_db_session()
    query = db.query(WhatsAppOutbox)
    status = request.args.get("status")
    if status:
        query = query.filter(WhatsAppOutbox.status == status)
    rows = query.order_by(WhatsAppOutbox.id.desc()).limit(200).all()
    return jsonify([outbox_to_dict(r) for r in rows])


@bp.post("/outbox/<int:outbox_id>/retry")
def retry(outbox_id: int):
    row = retry_outbox(outbox_id)
    if not row:
        raise ApiError(404, "WhatsApp outbox entry not found")
    return jsonify(outbox_to_dict(row))


@bp.post("/party-statement/<int:party_id>/send")
def send_party_statement(party_id: int):
    """Send the party's account statement PDF on WhatsApp (on demand)."""
    db = get_db_session()
    outbox = queue_document(db, "party_statement", party_id, force=True)
    result = outbox_to_dict(outbox)
    result["ok"] = outbox.status in ("pending", "sent", "delivered", "read")
    return jsonify(result)


@bp.get("/webhook")
def verify_webhook():
    expected = (os.environ.get("WHATSAPP_VERIFY_TOKEN") or "").strip()
    if (request.args.get("hub.mode") == "subscribe" and expected
            and request.args.get("hub.verify_token") == expected):
        return request.args.get("hub.challenge", ""), 200
    return "Forbidden", 403


@bp.post("/webhook")
def receive_webhook():
    payload = request.get_json(silent=True) or {}
    statuses = []
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            value = change.get("value") or {}
            statuses.extend(value.get("statuses") or [])
    if statuses:
        with SessionLocal() as db:
            for item in statuses:
                message_id = item.get("id")
                status = item.get("status")  # sent | delivered | read | failed
                if not message_id or status not in ("sent", "delivered", "read", "failed"):
                    continue
                row = (db.query(WhatsAppOutbox)
                       .filter(WhatsAppOutbox.message_id == message_id).first())
                if not row:
                    continue
                # Never move a message backwards (read -> delivered etc.).
                order = {"pending": 0, "failed": 0, "sent": 1, "delivered": 2, "read": 3}
                if status == "failed" or order.get(status, 0) >= order.get(row.status, 0):
                    row.status = status
                if status == "failed":
                    errors = item.get("errors") or []
                    if errors:
                        row.error = str(errors[0].get("title") or errors[0])
            db.commit()
    return jsonify({"ok": True})
