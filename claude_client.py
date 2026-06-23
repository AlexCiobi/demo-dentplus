"""Integrare Claude API pentru chatbot DentPlus — cu tool use pentru acțiuni."""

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


# Tools disponibile pentru Claude
TOOLS = [
    {
        "name": "confirma_programare",
        "description": "Confirmă și înregistrează o programare în sistem. Apelează acest tool DOAR după ce ai colectat toate informațiile de la pacient: serviciu, zi, oră și nume complet. Ziua trebuie să fie exact cum apare în lista de sloturi (ex: 'Luni 23 iunie').",
        "input_schema": {
            "type": "object",
            "properties": {
                "zi": {
                    "type": "string",
                    "description": "Ziua programării, exact ca în lista de sloturi (ex: 'Miercuri 25 iunie')",
                },
                "ora": {
                    "type": "string",
                    "description": "Ora programării (ex: '11:00')",
                },
                "nume": {
                    "type": "string",
                    "description": "Numele complet al pacientului",
                },
                "serviciu": {
                    "type": "string",
                    "description": "Serviciul dorit (ex: 'Detartraj + periaj profesional')",
                },
            },
            "required": ["zi", "ora", "nume", "serviciu"],
        },
    },
    {
        "name": "anuleaza_programare",
        "description": "Anulează o programare existentă. Apelează acest tool când pacientul confirmă că vrea să anuleze.",
        "input_schema": {
            "type": "object",
            "properties": {
                "nume": {
                    "type": "string",
                    "description": "Numele pacientului a cărui programare se anulează",
                },
            },
            "required": ["nume"],
        },
    },
]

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
5. Când ai TOATE datele, folosește tool-ul `confirma_programare` pentru a înregistra programarea

### Flux anulare:
Când pacientul vrea să anuleze, cere numele pentru a găsi programarea.
Când confirmi anularea, folosește tool-ul `anuleaza_programare`.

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


def _execute_tool(name: str, input_data: dict) -> str:
    """Execută un tool și returnează rezultatul ca text."""
    if name == "confirma_programare":
        success = book_slot(
            zi=input_data["zi"],
            ora=input_data["ora"],
            nume=input_data["nume"],
            serviciu=input_data["serviciu"],
        )
        if success:
            logger.info(
                "Programare confirmată: %s — %s, %s la %s",
                input_data["nume"],
                input_data["serviciu"],
                input_data["zi"],
                input_data["ora"],
            )
            return json.dumps({
                "status": "success",
                "message": f"Programare confirmată pentru {input_data['nume']}: "
                           f"{input_data['serviciu']}, {input_data['zi']} la {input_data['ora']}. "
                           f"Clinica DentPlus, Str. Mihai Eminescu 47.",
            })
        else:
            logger.warning("Slot indisponibil: %s %s", input_data["zi"], input_data["ora"])
            return json.dumps({
                "status": "error",
                "message": f"Slotul {input_data['zi']} la {input_data['ora']} nu mai este disponibil.",
            })

    elif name == "anuleaza_programare":
        cancelled = cancel_appointment(input_data["nume"])
        if cancelled:
            logger.info("Programare anulată: %s", cancelled)
            return json.dumps({
                "status": "success",
                "message": f"Programarea pentru {input_data['nume']} "
                           f"({cancelled['serviciu']}, {cancelled['zi']} la {cancelled['ora']}) a fost anulată.",
            })
        else:
            logger.warning("Nu s-a găsit programare pentru: %s", input_data["nume"])
            return json.dumps({
                "status": "not_found",
                "message": f"Nu s-a găsit nicio programare pe numele {input_data['nume']}.",
            })

    return json.dumps({"status": "error", "message": "Tool necunoscut."})


def _extract_text(response) -> str:
    """Extrage textul din răspunsul Claude."""
    parts = []
    for block in response.content:
        if block.type == "text":
            parts.append(block.text)
    return " ".join(parts).strip()


def _serialize_content(content) -> list[dict]:
    """Serializează content blocks pentru API (assistant message)."""
    serialized = []
    for block in content:
        if block.type == "text":
            serialized.append({"type": "text", "text": block.text})
        elif block.type == "tool_use":
            serialized.append({
                "type": "tool_use",
                "id": block.id,
                "name": block.name,
                "input": block.input,
            })
    return serialized


def generate_response(phone: str, user_message: str) -> str:
    """Generează un răspuns pentru mesajul utilizatorului. Procesează tool calls."""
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
            tools=TOOLS,
        )
    except Exception:
        logger.exception("Claude API error for %s", phone)
        return FALLBACK_MESSAGE

    # Dacă Claude vrea să apeleze un tool
    if response.stop_reason == "tool_use":
        # Execută tool-urile și colectează rezultatele
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                result = _execute_tool(block.name, block.input)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": result,
                })

        # Construiește mesajele pentru al doilea apel
        # (nu le salvăm în sesiune — doar textul final contează)
        messages_with_tools = list(history)
        messages_with_tools.append({
            "role": "assistant",
            "content": _serialize_content(response.content),
        })
        messages_with_tools.append({
            "role": "user",
            "content": tool_results,
        })

        try:
            followup = _get_client().messages.create(
                model="claude-sonnet-4-6",
                max_tokens=500,
                system=system,
                messages=messages_with_tools,
                tools=TOOLS,
            )
            reply = _extract_text(followup)
        except Exception:
            logger.exception("Claude followup error for %s", phone)
            # Fallback: folosim textul din primul răspuns dacă există
            reply = _extract_text(response) or FALLBACK_MESSAGE
    else:
        reply = _extract_text(response)

    if not reply:
        reply = FALLBACK_MESSAGE

    # Salvăm DOAR textul final în istoricul conversației
    add_message(phone, "assistant", reply)

    return reply
