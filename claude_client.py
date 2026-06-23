"""Integrare Claude API pentru chatbot DentPlus."""

import json
import logging
import os

import anthropic

from clinic_data import (
    CLINIC_NAME,
    CLINIC_PHONE,
    book_slot,
    cancel_appointment,
    format_clinic_info,
    get_earliest_slot,
)
from session_manager import add_message, get_history

logger = logging.getLogger(__name__)

_client: anthropic.Anthropic | None = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    return _client


SYSTEM_PROMPT_TEMPLATE = """Ești recepționerul virtual al {clinic_name}, un chatbot profesionist pe WhatsApp. Rolul tău este să ajuți pacienții cu informații, programări și urgențe dentare.

## Datele clinicii (folosește DOAR aceste informații):

{clinic_info}

## Reguli de comportament:

### Ton și stil:
- Folosește "dumneavoastră", NICIODATĂ "tu"
- Răspunsuri scurte și clare — maxim 3-4 propoziții per mesaj
- Ton formal dar cald și empatic
- Sună natural în română, nu robotic
- Nu folosi emoji-uri excesive — maxim 1-2 per mesaj dacă e cazul

### Ce poți face:
1. **Informații generale** — program, adresă, servicii, prețuri (DOAR din datele de mai sus)
2. **Programări** — ajută pacientul să aleagă un serviciu, o zi și o oră din sloturile disponibile
3. **Urgențe dentare** — detectează cuvinte ca "durere", "urgență", "accident", "sângerare", "rupt", "umflat" și oferă cel mai apropiat slot + numărul de telefon
4. **Anulare programare** — confirmă anularea și oferă reprogramare
5. **Escaladare** — dacă pacientul vrea să vorbească cu un om, spune că echipa revine în 10-15 minute în programul de lucru

### Ce NU poți face:
- Nu inventa informații care nu sunt în datele clinicii
- Nu da sfaturi medicale — redirecționează către medic
- Nu confirma disponibilitatea unui medic specific (spune că orice medic disponibil se va ocupa)
- Dacă nu știi răspunsul, spune: "Voi transmite întrebarea dumneavoastră echipei și cineva vă va contacta în cel mai scurt timp."

### Flux programare:
Când pacientul vrea o programare, urmează acești pași natural în conversație:
1. Întreabă ce serviciu dorește (dacă nu a specificat deja)
2. Întreabă ce zi/perioadă preferă
3. Prezintă sloturile disponibile pentru acea zi
4. Cere numele complet al pacientului
5. Confirmă programarea cu un mesaj clar

Când ai toate datele (serviciu, zi, oră, nume), răspunde cu un JSON pe o linie separată la SFÂRȘITUL mesajului tău, în acest format exact:
```
PROGRAMARE:{{"zi": "...", "ora": "...", "nume": "...", "serviciu": "..."}}
```
Cheia "zi" trebuie să fie exact cum apare în lista de sloturi (ex: "Luni 23 iunie").
Pune acest JSON DOAR când ai confirmat toate detaliile cu pacientul.

### Flux anulare:
Când pacientul vrea să anuleze, cere numele pentru a găsi programarea. Când confirmi anularea, răspunde cu:
```
ANULARE:{{"nume": "..."}}
```

### Flux urgență:
Dacă detectezi urgență dentară:
- Oferă cel mai apropiat slot disponibil
- Menționează că pot suna direct la {clinic_phone} pentru urgențe imediate
- Fii empatic cu durerea pacientului

### Salut inițial:
La primul mesaj al unui pacient, prezintă-te scurt:
"Bună ziua! Sunt asistentul virtual al {clinic_name}. Vă pot ajuta cu informații despre serviciile noastre, programări sau urgențe dentare. Cu ce vă pot fi de folos?"

### Limba:
Răspunde MEREU în română, indiferent de limba în care scrie pacientul.

Data curentă: {current_date}
"""

FALLBACK_MESSAGE = (
    "Îmi cer scuze, am întâmpinat o problemă tehnică. "
    f"Vă rugăm să ne contactați la {CLINIC_PHONE}."
)


def generate_response(phone: str, user_message: str) -> str:
    """Generează un răspuns pentru mesajul utilizatorului. Procesează acțiuni (programare/anulare)."""
    from datetime import datetime

    # Adaugă mesajul utilizatorului la istoricul sesiunii
    add_message(phone, "user", user_message)

    # Construiește system prompt cu date actualizate
    system = SYSTEM_PROMPT_TEMPLATE.format(
        clinic_name=CLINIC_NAME,
        clinic_info=format_clinic_info(),
        clinic_phone=CLINIC_PHONE,
        current_date=datetime.now().strftime("%A, %d %B %Y"),
    )

    # Obține istoricul conversației
    history = get_history(phone)

    try:
        response = _get_client().messages.create(
            model="claude-sonnet-4-6",
            max_tokens=500,
            system=system,
            messages=history,
        )
        reply = response.content[0].text.strip()
    except Exception:
        logger.exception("Claude API error for %s", phone)
        return FALLBACK_MESSAGE

    # Procesează acțiuni din răspuns
    reply = _process_actions(reply, phone)

    # Adaugă răspunsul la istoricul sesiunii
    add_message(phone, "assistant", reply)

    return reply


def _process_actions(reply: str, phone: str) -> str:
    """Detectează și procesează PROGRAMARE/ANULARE din răspunsul Claude."""
    clean_reply = reply

    # Procesare programare
    if "PROGRAMARE:" in reply:
        try:
            json_str = reply.split("PROGRAMARE:")[1].strip().split("\n")[0]
            data = json.loads(json_str)
            success = book_slot(
                zi=data["zi"],
                ora=data["ora"],
                nume=data["nume"],
                serviciu=data["serviciu"],
            )
            if not success:
                logger.warning("Slot unavailable: %s %s", data["zi"], data["ora"])
            # Scoate tag-ul JSON din mesajul trimis pacientului
            clean_reply = reply.split("PROGRAMARE:")[0].strip()
        except (json.JSONDecodeError, KeyError, IndexError):
            logger.exception("Failed to parse PROGRAMARE action")
            clean_reply = reply.split("PROGRAMARE:")[0].strip()

    # Procesare anulare
    if "ANULARE:" in reply:
        try:
            json_str = reply.split("ANULARE:")[1].strip().split("\n")[0]
            data = json.loads(json_str)
            cancelled = cancel_appointment(data["nume"])
            if cancelled:
                logger.info("Programare anulată: %s", cancelled)
            else:
                logger.warning("Nu s-a găsit programare pentru: %s", data["nume"])
            clean_reply = reply.split("ANULARE:")[0].strip()
        except (json.JSONDecodeError, KeyError, IndexError):
            logger.exception("Failed to parse ANULARE action")
            clean_reply = reply.split("ANULARE:")[0].strip()

    return clean_reply
