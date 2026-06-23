"""Date hardcodate Clinica DentPlus pentru demo."""

from datetime import datetime, timedelta

CLINIC_NAME = "Clinica DentPlus"
CLINIC_ADDRESS = "Str. Mihai Eminescu 47, Sector 2, București"
CLINIC_PHONE = "0721 234 567"
CLINIC_EMAIL = "contact@dentplus.ro"

PROGRAM = {
    "Luni–Vineri": "09:00–19:00",
    "Sâmbătă": "09:00–14:00",
    "Duminică": "închis",
}

SERVICII: list[dict[str, str]] = [
    {"serviciu": "Consultație inițială", "pret": "150 RON"},
    {"serviciu": "Detartraj + periaj profesional", "pret": "250 RON"},
    {"serviciu": "Plombă (obturație)", "pret": "200–350 RON"},
    {"serviciu": "Extracție simplă", "pret": "200 RON"},
    {"serviciu": "Albire dentară (in-office)", "pret": "800 RON"},
    {"serviciu": "Coroană zirconiu", "pret": "1.200 RON"},
    {"serviciu": "Radiografie dentară", "pret": "80 RON"},
    {"serviciu": "Urgență dentară", "pret": "200 RON"},
]

MEDICI = [
    {"nume": "Dr. Ana Ionescu", "specialitate": "Medicină dentară generală"},
    {"nume": "Dr. Mihai Popescu", "specialitate": "Ortodonție"},
    {"nume": "Dr. Elena Radu", "specialitate": "Estetică dentară"},
]

# Sloturi disponibile — mutabile, se elimina la programare
_INITIAL_SLOTS: dict[str, list[str]] = {
    "Luni 23 iunie": ["10:00", "11:00", "14:00", "16:00"],
    "Marți 24 iunie": ["09:00", "10:30", "15:00", "17:00"],
    "Miercuri 25 iunie": ["11:00", "13:00", "16:30"],
    "Joi 26 iunie": ["09:30", "14:00", "18:00"],
    "Vineri 27 iunie": ["10:00", "12:00", "15:30"],
    "Sâmbătă 28 iunie": ["09:00", "10:00", "11:00"],
}

# Working copy — gets modified when appointments are booked
sloturi_disponibile: dict[str, list[str]] = {
    k: list(v) for k, v in _INITIAL_SLOTS.items()
}

# Programări confirmate — pentru anulări
programari: list[dict] = []


def reset_slots() -> None:
    """Resetează sloturile la starea inițială (util pentru restart demo)."""
    global sloturi_disponibile, programari
    sloturi_disponibile = {k: list(v) for k, v in _INITIAL_SLOTS.items()}
    programari = []


def book_slot(zi: str, ora: str, nume: str, serviciu: str) -> bool:
    """Rezervă un slot. Returnează True dacă a fost disponibil."""
    if zi in sloturi_disponibile and ora in sloturi_disponibile[zi]:
        sloturi_disponibile[zi].remove(ora)
        programari.append({
            "nume": nume,
            "zi": zi,
            "ora": ora,
            "serviciu": serviciu,
            "telefon": "",  # se completează din sesiune
        })
        return True
    return False


def cancel_appointment(nume: str) -> dict | None:
    """Anulează programarea unui pacient (după nume). Returnează programarea anulată."""
    for i, prog in enumerate(programari):
        if prog["nume"].lower() == nume.lower():
            cancelled = programari.pop(i)
            # Pune slotul înapoi
            zi = cancelled["zi"]
            ora = cancelled["ora"]
            if zi in sloturi_disponibile:
                sloturi_disponibile[zi].append(ora)
                sloturi_disponibile[zi].sort()
            return cancelled
    return None


def get_earliest_slot() -> tuple[str, str] | None:
    """Returnează cel mai apropiat slot disponibil (pentru urgențe)."""
    for zi, ore in sloturi_disponibile.items():
        if ore:
            return (zi, ore[0])
    return None


def format_clinic_info() -> str:
    """Formatează toate datele clinicii ca text pentru system prompt."""
    lines = [
        f"Numele clinicii: {CLINIC_NAME}",
        f"Adresă: {CLINIC_ADDRESS}",
        f"Telefon: {CLINIC_PHONE}",
        f"Email: {CLINIC_EMAIL}",
        "",
        "Program:",
    ]
    for zi, ore in PROGRAM.items():
        lines.append(f"  {zi}: {ore}")

    lines.append("\nServicii și prețuri:")
    for s in SERVICII:
        lines.append(f"  - {s['serviciu']}: {s['pret']}")

    lines.append("\nMedici disponibili:")
    for m in MEDICI:
        lines.append(f"  - {m['nume']} — {m['specialitate']}")

    lines.append("\nSloturi disponibile pentru programare:")
    for zi, ore in sloturi_disponibile.items():
        if ore:
            lines.append(f"  {zi}: {', '.join(ore)}")
        else:
            lines.append(f"  {zi}: (complet)")

    if programari:
        lines.append("\nProgramări existente:")
        for p in programari:
            lines.append(f"  - {p['nume']}: {p['serviciu']} — {p['zi']} la {p['ora']}")

    return "\n".join(lines)
