"""Trimitere mesaje WhatsApp prin Meta Cloud API."""

import logging
import os

import httpx

logger = logging.getLogger(__name__)

GRAPH_API_URL = "https://graph.facebook.com/v21.0"


def _get_config() -> tuple[str, str]:
    token = os.getenv("WHATSAPP_TOKEN", "")
    phone_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
    return token, phone_id


def _is_configured() -> bool:
    token, phone_id = _get_config()
    return bool(token and phone_id)


def send_message(to: str, body: str) -> bool:
    """Trimite un mesaj text pe WhatsApp. Returnează True la succes."""
    if not _is_configured():
        logger.info("[MOCK WhatsApp] Către %s:\n%s", to, body)
        return True

    token, phone_id = _get_config()
    url = f"{GRAPH_API_URL}/{phone_id}/messages"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": body},
    }
    try:
        resp = httpx.post(url, json=payload, headers=headers, timeout=10)
        resp.raise_for_status()
        logger.info("Mesaj trimis către %s", to)
        return True
    except httpx.HTTPStatusError as exc:
        logger.error(
            "WhatsApp send failed: %s — %s",
            exc.response.status_code,
            exc.response.text,
        )
        return False
    except Exception:
        logger.exception("WhatsApp send error către %s", to)
        return False


def mark_as_read(message_id: str) -> None:
    """Marchează un mesaj ca citit (seen) în WhatsApp."""
    if not _is_configured():
        return

    token, phone_id = _get_config()
    url = f"{GRAPH_API_URL}/{phone_id}/messages"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "status": "read",
        "message_id": message_id,
    }
    try:
        httpx.post(url, json=payload, headers=headers, timeout=5)
    except Exception:
        logger.exception("Failed to mark message %s as read", message_id)
