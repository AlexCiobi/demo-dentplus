"""FastAPI app — webhook WhatsApp pentru Clinica DentPlus demo."""

import logging
import os

from dotenv import load_dotenv

load_dotenv()

from fastapi import BackgroundTasks, FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, Response

from claude_client import generate_response
from clinic_data import reset_slots
from session_manager import is_duplicate, reset_all
from whatsapp_client import mark_as_read, send_message

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(title="DentPlus Demo — Recepta WhatsApp Bot")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Webhook verification (Meta sends GET to verify) ──────────────────────


@app.get("/webhook")
def verify_webhook(
    hub_mode: str = Query(alias="hub.mode", default=""),
    hub_verify_token: str = Query(alias="hub.verify_token", default=""),
    hub_challenge: str = Query(alias="hub.challenge", default=""),
):
    """Verificare webhook Meta — returnează challenge dacă token-ul e corect."""
    expected = os.getenv("VERIFY_TOKEN", "dentplus_demo_2024")
    if hub_mode == "subscribe" and hub_verify_token == expected:
        logger.info("Webhook verified successfully")
        return PlainTextResponse(hub_challenge)
    logger.warning("Webhook verification failed")
    return Response(status_code=403)


# ── Message receiver (Meta sends POST with messages) ─────────────────────


@app.post("/webhook")
async def receive_message(request: Request, background_tasks: BackgroundTasks):
    """Primește mesaje WhatsApp de la Meta Cloud API."""
    try:
        body = await request.json()
        entries = body.get("entry", [])
        for entry in entries:
            for change in entry.get("changes", []):
                value = change.get("value", {})
                messages = value.get("messages", [])
                for message in messages:
                    if message.get("type") != "text":
                        continue

                    message_id = message.get("id", "")
                    if is_duplicate(message_id):
                        logger.info("Duplicate message ignored: %s", message_id)
                        continue

                    from_number = message["from"]
                    text = message["text"]["body"]

                    logger.info("Mesaj primit de la %s: %s", from_number, text)

                    background_tasks.add_task(
                        _handle_message,
                        from_number=from_number,
                        text=text,
                        message_id=message_id,
                    )
    except Exception:
        logger.exception("Eroare la procesarea webhook-ului")

    # Returnează 200 imediat (Meta așteaptă confirmare rapidă)
    return {"status": "ok"}


async def _handle_message(from_number: str, text: str, message_id: str) -> None:
    """Procesează un mesaj: generează răspuns cu Claude și trimite pe WhatsApp."""
    try:
        # Marchează mesajul ca citit
        mark_as_read(message_id)

        # Generează răspuns
        reply = generate_response(from_number, text)

        # Trimite răspunsul pe WhatsApp
        send_message(from_number, reply)

    except Exception:
        logger.exception("Eroare la procesarea mesajului de la %s", from_number)
        send_message(
            from_number,
            "Îmi cer scuze, am întâmpinat o problemă tehnică. "
            "Vă rugăm să ne contactați la 0721 234 567.",
        )


# ── Utilități demo ───────────────────────────────────────────────────────


@app.post("/reset")
def reset_demo():
    """Resetează toate sesiunile și sloturile la starea inițială (pentru demo)."""
    reset_all()
    reset_slots()
    logger.info("Demo resetat complet")
    return {"status": "reset", "message": "Sesiuni și sloturi resetate."}


@app.get("/health")
def health():
    """Health check."""
    return {"status": "ok", "service": "dentplus-demo"}
