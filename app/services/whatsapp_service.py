"""Meta WhatsApp Business Cloud API sender.

Business-initiated messages (a bill sent to a customer who has not messaged
the shop in the last 24 hours) must use a pre-approved *template* message.
Every template used here has a DOCUMENT header (the PDF) and three body
variables: {{1}} party name, {{2}} document number, {{3}} amount/balance.
See WHATSAPP_SETUP.md for the exact template texts to create in
WhatsApp Manager.

Environment variables:
    WHATSAPP_TOKEN            Permanent System User access token.
    WHATSAPP_PHONE_ID         WhatsApp Business phone-number ID.
    WHATSAPP_COUNTRY_CODE     Default "91".
    WHATSAPP_TEMPLATE_LANGUAGE  Default "en".
    WHATSAPP_TEMPLATE_SALE_BILL / _PURCHASE_BILL / _RECEIPT / _PAYMENT /
    WHATSAPP_TEMPLATE_PARTY_STATEMENT
                              Approved template names (defaults below).
    WHATSAPP_AUTO_SEND        "0" disables automatic sending on save.
    WHATSAPP_SEND_SYNC        "1" sends inline instead of a background
                              thread (used by tests).
    WHATSAPP_VERIFY_TOKEN     Token for the delivery-status webhook.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import requests

GRAPH_API_VERSION = "v21.0"
GRAPH_API_BASE = f"https://graph.facebook.com/{GRAPH_API_VERSION}"

DEFAULT_TEMPLATES = {
    "sale": "sale_bill",
    "purchase": "purchase_bill",
    "receipt": "payment_receipt",
    "payment": "payment_made",
    "party_statement": "party_statement",
}

_TEMPLATE_ENV = {
    "sale": "WHATSAPP_TEMPLATE_SALE_BILL",
    "purchase": "WHATSAPP_TEMPLATE_PURCHASE_BILL",
    "receipt": "WHATSAPP_TEMPLATE_RECEIPT",
    "payment": "WHATSAPP_TEMPLATE_PAYMENT",
    "party_statement": "WHATSAPP_TEMPLATE_PARTY_STATEMENT",
}


class WhatsAppConfigError(Exception):
    """Raised when required WhatsApp Cloud API environment variables are missing."""


class WhatsAppApiError(Exception):
    """Raised when the Meta WhatsApp Cloud API returns an error."""


def template_name_for(doc_type: str) -> str:
    env_key = _TEMPLATE_ENV.get(doc_type, "")
    return (os.environ.get(env_key) or DEFAULT_TEMPLATES.get(doc_type, "")).strip()


def is_configured() -> bool:
    return bool((os.environ.get("WHATSAPP_TOKEN") or "").strip()
                and (os.environ.get("WHATSAPP_PHONE_ID") or "").strip())


def auto_send_enabled() -> bool:
    return (os.environ.get("WHATSAPP_AUTO_SEND", "1") or "1").strip() != "0"


def normalize_mobile(mobile: str | None, country_code: str | None = None) -> str:
    """Normalize a phone number by stripping non-digits and prepending country code for 10-digit numbers."""
    digits = re.sub(r"\D", "", mobile or "")
    if digits.startswith("0") and len(digits) == 11:
        digits = digits[1:]
    if len(digits) < 10:
        raise ValueError("Party mobile number is missing or invalid")
    code = re.sub(r"\D", "", country_code or os.environ.get("WHATSAPP_COUNTRY_CODE", "91")) or "91"
    if len(digits) == 10:
        return f"{code}{digits}"
    return digits


def _config() -> tuple[str, str]:
    token = (os.environ.get("WHATSAPP_TOKEN") or "").strip()
    phone_id = (os.environ.get("WHATSAPP_PHONE_ID") or "").strip()
    if not token or not phone_id:
        raise WhatsAppConfigError(
            "WhatsApp Cloud API is not configured. Set WHATSAPP_TOKEN and WHATSAPP_PHONE_ID."
        )
    return token, phone_id


def _extract_meta_error(resp: requests.Response) -> str:
    try:
        payload = resp.json()
        err = payload.get("error")
        if isinstance(err, dict):
            msg = err.get("message") or str(err)
            code = err.get("code")
            return f"{resp.status_code} (code {code}): {msg}" if code else f"{resp.status_code}: {msg}"
    except Exception:
        pass
    return f"{resp.status_code}: {resp.text[:300]}"


def _upload_media(token: str, phone_id: str, pdf_path: Path) -> str:
    with open(pdf_path, "rb") as pdf_file:
        resp = requests.post(
            f"{GRAPH_API_BASE}/{phone_id}/media",
            headers={"Authorization": f"Bearer {token}"},
            data={"messaging_product": "whatsapp", "type": "application/pdf"},
            files={"file": (pdf_path.name, pdf_file, "application/pdf")},
            timeout=30,
        )
    if not resp.ok:
        raise WhatsAppApiError(f"Meta Media API error ({_extract_meta_error(resp)})")
    media_id = resp.json().get("id")
    if not media_id:
        raise WhatsAppApiError("Meta Media API did not return a media id")
    return media_id


def _post_message(token: str, phone_id: str, payload: dict) -> str | None:
    resp = requests.post(
        f"{GRAPH_API_BASE}/{phone_id}/messages",
        headers={"Authorization": f"Bearer {token}"},
        json=payload,
        timeout=30,
    )
    if not resp.ok:
        raise WhatsAppApiError(f"Meta Messages API error ({_extract_meta_error(resp)})")
    messages = resp.json().get("messages") or []
    if messages and isinstance(messages[0], dict):
        return messages[0].get("id")
    return None


def send_template_document(
    to_mobile: str,
    pdf_path: Path,
    template_name: str,
    body_params: list[str],
    language: str | None = None,
) -> dict:
    """Send a PDF as the document header of an approved utility template.

    This is the only form Meta delivers outside the 24-hour customer
    service window, so it is used for all automatic document sending.
    """
    if not template_name:
        raise WhatsAppConfigError("WhatsApp template name is not configured for this document type.")
    token, phone_id = _config()
    normalized_to = normalize_mobile(to_mobile)
    media_id = _upload_media(token, phone_id, pdf_path)
    payload = {
        "messaging_product": "whatsapp",
        "to": normalized_to,
        "type": "template",
        "template": {
            "name": template_name,
            "language": {"code": language or os.environ.get("WHATSAPP_TEMPLATE_LANGUAGE", "en")},
            "components": [
                {
                    "type": "header",
                    "parameters": [
                        {"type": "document",
                         "document": {"id": media_id, "filename": pdf_path.name}}
                    ],
                },
                {
                    "type": "body",
                    "parameters": [
                        {"type": "text", "text": str(p)} for p in body_params
                    ],
                },
            ],
        },
    }
    message_id = _post_message(token, phone_id, payload)
    return {"ok": True, "to": normalized_to, "media_id": media_id, "message_id": message_id}


def send_rate_bill_pdf(to_mobile: str, pdf_path: Path, bill_no: str,
                       party_name: str = "", amount: str = "") -> dict:
    """Send a Rate Bill PDF. Uses the approved sale-bill template."""
    return send_template_document(
        to_mobile,
        pdf_path,
        template_name_for("sale"),
        [party_name or "Customer", str(bill_no), amount or "-"],
    )


def send_text_message(to_mobile: str, text: str) -> dict:
    """Free-form text reply. Meta only delivers this inside the 24-hour
    customer service window opened by the customer's last message."""
    token, phone_id = _config()
    normalized_to = normalize_mobile(to_mobile)
    message_id = _post_message(token, phone_id, {
        "messaging_product": "whatsapp",
        "to": normalized_to,
        "type": "text",
        "text": {"body": text},
    })
    return {"ok": True, "to": normalized_to, "message_id": message_id}
