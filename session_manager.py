"""Gestionare sesiuni conversație în memorie."""

import time
from collections import defaultdict, deque

SESSION_TIMEOUT = 30 * 60  # 30 minute în secunde
MAX_HISTORY = 20  # maxim 20 mesaje per sesiune (10 perechi user/assistant)

_sessions: dict[str, dict] = {}
_processed_ids: set[str] = set()


def _new_session() -> dict:
    return {
        "history": deque(maxlen=MAX_HISTORY),
        "last_active": time.time(),
    }


def get_session(phone: str) -> dict:
    """Returnează sesiunea pentru un număr de telefon. Creează una nouă dacă nu există sau a expirat."""
    now = time.time()
    if phone in _sessions:
        session = _sessions[phone]
        if now - session["last_active"] > SESSION_TIMEOUT:
            # Sesiune expirată — resetează
            _sessions[phone] = _new_session()
        else:
            session["last_active"] = now
    else:
        _sessions[phone] = _new_session()
    return _sessions[phone]


def add_message(phone: str, role: str, content: str) -> None:
    """Adaugă un mesaj la istoricul sesiunii."""
    session = get_session(phone)
    session["history"].append({"role": role, "content": content})
    session["last_active"] = time.time()


def get_history(phone: str) -> list[dict[str, str]]:
    """Returnează istoricul conversației ca listă de dicte."""
    session = get_session(phone)
    return list(session["history"])


def is_duplicate(message_id: str) -> bool:
    """Verifică dacă mesajul a fost deja procesat (deduplicare Meta)."""
    if message_id in _processed_ids:
        return True
    _processed_ids.add(message_id)
    # Limita la 1000 ID-uri pentru a nu consuma memorie infinit
    if len(_processed_ids) > 1000:
        # Păstrează doar ultimele 500
        excess = len(_processed_ids) - 500
        for _ in range(excess):
            _processed_ids.pop()
    return False


def reset_all() -> None:
    """Resetează toate sesiunile (util la restart demo)."""
    _sessions.clear()
    _processed_ids.clear()
