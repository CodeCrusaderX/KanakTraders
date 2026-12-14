from __future__ import annotations

import os
import re
from pathlib import Path

import requests

GRAPH_API_VERSION = "v21.0"
GRAPH_API_BASE = f"https://graph.facebook.com/{GRAPH_API_VERSION}"


class WhatsAppConfigError(Exception):
    """Raised when required WhatsApp Cloud API environment variables are missing."""


class WhatsAppApiError(Exception):
    """Raised when the Meta WhatsApp Cloud API returns an error."""


def normalize_mobile(mobile: str | None, country_code: str | None = None) -> str:
    """Normalize a phone number by stripping non-digits and prepending country code for 10-digit numbers."""
    digits = re.sub(r"\D", "", mobile or "")
    if not digits:
        raise ValueError("Party mobile number is missing or invalid")
    code = re.sub(r"\D", "", country_code or os.environ.get("WHATSAPP_COUNTRY_CODE", "91")) or "91"
    if len(digits) == 10:
        return f"{code}{digits}"
    return digits


def _extract_meta_error(resp: requests.Response) -> str:
    try:
        payload = resp.json()
        err = payload.get("error")
        if isinstance(err, dict):
            msg = err.get("message") or str(err)
            return f"{resp.status_code}: {msg}"
    except Exception:
        pass
    return f"{resp.status_code}: {resp.text[:300]}"


def send_rate_bill_pdf(to_mobile: str, pdf_path: Path, bill_no: str) -> dict:
    """Upload a Rate Bill PDF to Meta Media API and send it as a WhatsApp document message."""
    token = (os.environ.get("WHATSAPP_TOKEN") or "").strip()
    phone_id = (os.environ.get("WHATSAPP_PHONE_ID") or "").strip()
    if not token or not phone_id:
        raise WhatsAppConfigError(
            "WhatsApp Cloud API is not configured. Set WHATSAPP_TOKEN and WHATSAPP_PHONE_ID."
        )

    normalized_to = normalize_mobile(to_mobile)
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Upload PDF to Meta Media API
    media_url = f"{GRAPH_API_BASE}/{phone_id}/media"
    with open(pdf_path, "rb") as pdf_file:
        media_resp = requests.post(
            media_url,
            headers=headers,
            data={"messaging_product": "whatsapp", "type": "application/pdf"},
            files={"file": (pdf_path.name, pdf_file, "application/pdf")},
            timeout=30,
        )

    if not media_resp.ok:
        raise WhatsAppApiError(f"Meta Media API error ({_extract_meta_error(media_resp)})")

    media_data = media_resp.json()
    media_id = media_data.get("id")
    if not media_id:
        raise WhatsAppApiError("Meta Media API did not return a media id")

    # 2. Send document message via Meta Messages API
    messages_url = f"{GRAPH_API_BASE}/{phone_id}/messages"
    msg_payload = {
        "messaging_product": "whatsapp",
        "to": normalized_to,
        "type": "document",
        "document": {
            "id": media_id,
            "filename": pdf_path.name,
            "caption": f"Rate Bill #{bill_no}",
        },
    }
    msg_resp = requests.post(
        messages_url,
        headers=headers,
        json=msg_payload,
        timeout=30,
    )

    if not msg_resp.ok:
        raise WhatsAppApiError(f"Meta Messages API error ({_extract_meta_error(msg_resp)})")

    msg_data = msg_resp.json()
    messages = msg_data.get("messages") or []
    message_id = messages[0].get("id") if messages and isinstance(messages[0], dict) else None
    return {
        "ok": True,
        "to": normalized_to,
        "media_id": media_id,
        "message_id": message_id,
    }
