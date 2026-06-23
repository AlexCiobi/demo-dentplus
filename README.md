# Demo Clinica DentPlus — Recepta WhatsApp Bot

Chatbot WhatsApp functional pentru demonstrarea platformei Recepta in intalniri cu clienti. Simuleaza un receptioner AI pentru o clinica dentara fictiva (Clinica DentPlus, Bucuresti).

## Ce poate face

- Raspunde la intrebari despre program, servicii, preturi
- Programeaza pacienti (sloturi hardcodate pentru demo)
- Detecteaza urgente dentare si ofera cel mai rapid slot
- Anuleaza programari existente
- Escaladeaza la echipa umana cand pacientul cere
- Conversatie naturala 100% in romana

## Setup rapid

### 1. Instalare dependinte

```bash
cd demo-dentplus
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configurare variabile de mediu

```bash
cp .env.example .env
# Editeaza .env cu cheile tale
```

Ai nevoie de:
- `ANTHROPIC_API_KEY` — cheia API Anthropic (din console.anthropic.com)
- `WHATSAPP_TOKEN` — permanent access token Meta (vezi mai jos)
- `WHATSAPP_PHONE_NUMBER_ID` — Phone Number ID din Meta Business dashboard
- `VERIFY_TOKEN` — un string ales de tine (default: `dentplus_demo_2024`)

### 3. Setup Meta WhatsApp Business API

1. Mergi la developers.facebook.com
2. Creeaza o aplicatie noua (tip: Business)
3. Adauga produsul "WhatsApp"
4. Din WhatsApp > API Setup:
   - Copiaza **Phone Number ID** → `WHATSAPP_PHONE_NUMBER_ID`
   - Genereaza un **Permanent Token** → `WHATSAPP_TOKEN`
5. La "Webhook", configureaza:
   - URL: `https://<your-domain>/webhook`
   - Verify Token: valoarea din `.env` (default: `dentplus_demo_2024`)
   - Subscribed fields: `messages`

### 4. Testare locala cu ngrok

```bash
# Terminal 1: Porneste serverul
uvicorn main:app --host 0.0.0.0 --port 8000 --reload

# Terminal 2: Tunnel ngrok
ngrok http 8000
```

Copiaza URL-ul ngrok (ex: `https://abc123.ngrok.io/webhook`) in Meta Webhook config.

### 5. Deploy pe Railway

1. Push repo pe GitHub
2. Conecteaza repo-ul in railway.app
3. Adauga variabilele de mediu din `.env`
4. Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
5. Actualizeaza webhook URL-ul in Meta cu URL-ul Railway

## Scenarii de test pentru demo

Trimite aceste mesaje pe WhatsApp pentru a demonstra toate functionalitatile:

### Salut
> "Buna ziua"

### Informatii
> "Ce servicii oferiti?"
> "Cat costa o albire dentara?"
> "Ce program aveti?"
> "Unde sunteti situati?"

### Programare completa
> "As dori o programare"
> "Pentru un detartraj"
> "Miercuri daca se poate"
> "La 11:00 ar fi bine"
> "Popescu Maria"

### Urgenta
> "Am o durere foarte puternica de dinti"

### Anulare
> "Vreau sa anulez programarea"
> "Popescu Maria"

### Escaladare
> "As dori sa vorbesc cu cineva"

### Intrebare necunoscuta
> "Acceptati plata cu cardul?"

## Resetare demo

Intre demonstratii, reseteaza sloturile si sesiunile:

```bash
curl -X POST https://<your-domain>/reset
```

## Endpoint-uri

| Metoda | Ruta | Descriere |
|--------|------|-----------|
| GET | `/webhook` | Verificare webhook Meta |
| POST | `/webhook` | Primire mesaje WhatsApp |
| POST | `/reset` | Resetare demo (sloturi + sesiuni) |
| GET | `/health` | Health check |
