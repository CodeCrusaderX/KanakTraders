"""WhatsApp outbox API + Meta delivery-status webhook.

Webhook URL to register in the Meta app dashboard:
    https://<your-domain>/api/whatsapp/webhook
with the verify token from WHATSAPP_VERIFY_TOKEN, subscribed to "messages".
"""

from __future__ import annotations

import os

from flask import Blueprint, jsonify, request

from datetime import datetime, timedelta, timezone

from sqlalchemy import func

from app.db import SessionLocal
from app.models import Party, WhatsAppMessage, WhatsAppOutbox
from app.routers._helpers import ApiError, get_db_session
from app.services.whatsapp_notify import outbox_to_dict, queue_document, retry_outbox
from app.services.whatsapp_service import normalize_mobile, send_text_message

OPT_OUT_WORDS = {"stop", "unsubscribe", "opt out", "opt-out", "band karo"}
OPT_IN_WORDS = {"start", "subscribe", "opt in", "opt-in"}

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


def _match_party(db, mobile: str):
    """Match an inbound number to a party by its last 10 digits."""
    digits = "".join(ch for ch in (mobile or "") if ch.isdigit())
    if len(digits) < 10:
        return None
    suffix = digits[-10:]
    for party in db.query(Party).all():
        party_digits = "".join(ch for ch in (party.mobile or "") if ch.isdigit())
        if party_digits[-10:] == suffix:
            return party
    return None


def _store_inbound(db, value: dict) -> None:
    contacts = {c.get("wa_id"): (c.get("profile") or {}).get("name", "")
                for c in value.get("contacts") or []}
    for msg in value.get("messages") or []:
        wa_id = msg.get("id")
        if wa_id and db.query(WhatsAppMessage).filter(
                WhatsAppMessage.wa_message_id == wa_id).first():
            continue  # Meta retries webhooks; store each message once
        mobile = msg.get("from") or ""
        msg_type = msg.get("type") or "text"
        if msg_type == "text":
            body = (msg.get("text") or {}).get("body", "")
        elif msg_type in ("image", "document", "audio", "video"):
            body = f"[{msg_type}] {(msg.get(msg_type) or {}).get('caption', '')}".strip()
        elif msg_type == "button":
            body = (msg.get("button") or {}).get("text", "")
        elif msg_type == "interactive":
            reply = (msg.get("interactive") or {}).get("button_reply") or \
                    (msg.get("interactive") or {}).get("list_reply") or {}
            body = reply.get("title", "")
        else:
            body = f"[{msg_type} message]"
        party = _match_party(db, mobile)
        db.add(WhatsAppMessage(
            wa_message_id=wa_id, direction="in", mobile=mobile,
            party_id=party.id if party else None,
            party_name=(party.party_name if party else contacts.get(mobile, "")),
            msg_type=msg_type, body=body, is_read=False,
        ))
        if party:
            word = body.strip().lower()
            if word in OPT_OUT_WORDS:
                party.whatsapp_opt_in = False
            elif word in OPT_IN_WORDS:
                party.whatsapp_opt_in = True


@bp.post("/webhook")
def receive_webhook():
    payload = request.get_json(silent=True) or {}
    statuses = []
    values = []
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            value = change.get("value") or {}
            values.append(value)
            statuses.extend(value.get("statuses") or [])
    if any(v.get("messages") for v in values):
        with SessionLocal() as db:
            for value in values:
                _store_inbound(db, value)
            db.commit()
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


def _message_to_dict(row: WhatsAppMessage) -> dict:
    return {
        "id": row.id, "direction": row.direction, "mobile": row.mobile,
        "party_id": row.party_id, "party_name": row.party_name,
        "msg_type": row.msg_type, "body": row.body, "is_read": row.is_read,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


@bp.get("/inbox")
def list_conversations():
    """One row per customer number: last message + unread count."""
    db = get_db_session()
    rows = (db.query(WhatsAppMessage)
            .order_by(WhatsAppMessage.id.desc()).limit(1000).all())
    conversations: dict[str, dict] = {}
    for row in rows:
        conv = conversations.setdefault(row.mobile, {
            "mobile": row.mobile, "party_id": row.party_id,
            "party_name": row.party_name, "last_body": row.body,
            "last_direction": row.direction,
            "last_at": row.created_at.isoformat() if row.created_at else None,
            "unread": 0,
        })
        if row.direction == "in" and not row.is_read:
            conv["unread"] += 1
    return jsonify(sorted(conversations.values(),
                          key=lambda c: c["last_at"] or "", reverse=True))


@bp.get("/inbox/<mobile>")
def get_thread(mobile: str):
    db = get_db_session()
    rows = (db.query(WhatsAppMessage).filter(WhatsAppMessage.mobile == mobile)
            .order_by(WhatsAppMessage.id.asc()).limit(500).all())
    for row in rows:
        if row.direction == "in":
            row.is_read = True
    db.commit()
    last_in = next((r for r in reversed(rows) if r.direction == "in"), None)
    window_open = bool(last_in and last_in.created_at and
                       datetime.now(timezone.utc).replace(tzinfo=None)
                       - last_in.created_at < timedelta(hours=24))
    return jsonify({
        "mobile": mobile,
        "party_name": rows[-1].party_name if rows else "",
        "window_open": window_open,
        "messages": [_message_to_dict(r) for r in rows],
    })


@bp.post("/inbox/<mobile>/reply")
def reply(mobile: str):
    db = get_db_session()
    text = ((request.get_json(silent=True) or {}).get("text") or "").strip()
    if not text:
        raise ApiError(422, "Reply text is required")
    last_in = (db.query(WhatsAppMessage)
               .filter(WhatsAppMessage.mobile == mobile,
                       WhatsAppMessage.direction == "in")
               .order_by(WhatsAppMessage.id.desc()).first())
    if not last_in or not last_in.created_at or \
            datetime.now(timezone.utc).replace(tzinfo=None) - last_in.created_at >= timedelta(hours=24):
        raise ApiError(400, "24-hour reply window is closed for this customer; "
                            "only a template message can be sent now")
    try:
        result = send_text_message(mobile, text)
    except Exception as exc:  # noqa: BLE001
        raise ApiError(502, f"Failed to send WhatsApp reply: {exc}") from exc
    party = _match_party(db, mobile)
    row = WhatsAppMessage(
        wa_message_id=result.get("message_id"), direction="out", mobile=mobile,
        party_id=party.id if party else None,
        party_name=party.party_name if party else last_in.party_name,
        msg_type="text", body=text, is_read=True,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return jsonify(_message_to_dict(row))


@bp.get("/inbox-unread-count")
def unread_count():
    db = get_db_session()
    count = (db.query(func.count(WhatsAppMessage.id))
             .filter(WhatsAppMessage.direction == "in",
                     WhatsAppMessage.is_read.is_(False)).scalar())
    return jsonify({"unread": int(count or 0)})
