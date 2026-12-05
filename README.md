# Hospital Patient System (with MCP AI assistant)

A patient admission system for a hospital, with an optional AI assistant
built on the **Model Context Protocol (MCP)**.

- **Patients:** admit, search (name / ID / phone / CNIC), edit, discharge, print a record
- **Dashboard:** currently admitted, admitted today, discharged today
- **Staff logins:** admin and staff roles, each person with their own password
- **Activity log:** who admitted, changed or discharged which patient, and when
- **Daily automatic backup:** keeps the last 30 days in `backups/`
- **AI assistant (optional):** ask in English or Roman Urdu, e.g.
  *"Aaj kitne mareez admit hue?"* or *"Admit Ahmed Raza, 40, male, Cardiology"*.
  The AI always shows a summary and asks "Confirm?" before it saves anything.
- **Works on the hospital network:** other computers can open it in a browser

```
Browser  ──►  FastAPI web app (:9000)  ── login, forms, dashboard ──►  SQLite (hospital.db)
                     │
                     └─ AI chat ──►  Groq LLM  ◄──tools──►  MCP server (:8000, this PC only)
                                                               ├─ search / get / list patients
                                                               ├─ hospital_stats
                                                               ├─ admit / update / discharge
                                                               └─ search_drug (openFDA)
```

## Install (Windows)

1. Install Python from https://www.python.org (tick **"Add Python to PATH"**).
2. Download this project (green **Code** button → Download ZIP, or `gh repo clone`).
3. Double-click **`start.bat`**. The first time it installs everything and opens
   the `.env` settings file in Notepad. Fill in:
   - `HOSPITAL_NAME`: your hospital's name
   - `ADMIN_PASSWORD`: password for the first `admin` login
   - `SECRET_KEY`: any long random text (or run
     `python -c "import secrets; print(secrets.token_hex(32))"`)
   - `GROQ_API_KEY`: free key from https://console.groq.com/keys
     (or set `AI_ENABLED=false` to run without AI)
4. Double-click **`start.bat`** again. The browser opens http://127.0.0.1:9000.
   Log in as `admin`, then change the password (top right **Password** button).
5. **Admin** tab → **Add staff** for each receptionist / nurse / doctor.

Keep the black start.bat window open while the hospital uses the system.

## Use from other computers in the hospital

1. In `.env` set `APP_HOST=0.0.0.0` and restart `start.bat`.
   The window shows the address, e.g. `http://192.168.1.20:9000`.
2. Allow it through Windows Firewall when Windows asks (Private networks only).
3. On the other computers, open that address in Chrome.

## Backups

- A copy of the database is saved every day the system starts, in `backups/`.
  Admin can also click **Backup now**.
- Copy the `backups` folder to a USB drive or Google Drive regularly.
  If this computer's disk fails, that copy is your patient data.
- To restore: stop the system, replace `hospital.db` with a backup file
  (renamed to `hospital.db`), start again.

## Privacy and safety

- Everything (records, logins, backups) stays on this computer, **except** what
  you type in the **AI Assistant** tab: that text and the records the AI looks up
  are sent to Groq (a US AI company) to produce an answer. If your hospital does
  not allow that, set `AI_ENABLED=false`. The rest of the system works fully offline.
- AI answers can be wrong. The forms and the patient record are the source of truth.
- Medicine information comes from US FDA labels and is for reference only.
- Passwords are stored hashed (PBKDF2). Logins expire after `SESSION_HOURS`.

## Settings (`.env`)

| Setting | Meaning |
|---|---|
| `HOSPITAL_NAME` | Shown in the header and on printouts |
| `PATIENT_ID_PREFIX` | Patient IDs look like `MH-1001` |
| `AI_ENABLED` | `true` / `false` |
| `SEED_DEMO_DATA` | `true` adds 7 sample patients to an empty database (practice only) |
| `APP_HOST` | `127.0.0.1` = this PC only, `0.0.0.0` = hospital network |
| `BACKUP_KEEP` | Number of daily backups to keep |
| `SESSION_HOURS` | How long a login lasts |

## Developer notes

- `python main.py` starts everything; `python -m app.mcp_server` runs only the MCP
  server on `http://127.0.0.1:8000/mcp` (plug it into any MCP client).
- The database upgrades itself when new columns are added.

```
app/
  config.py        settings from .env
  database.py      schema, upgrades, demo data, backups, audit log
  auth.py          staff accounts, password hashing, login cookies
  tools/           patients.py (records), drugs.py (openFDA), fhir.py (demo)
  mcp_server.py    MCP server exposing the tools to the AI
  agent.py         Groq tool-calling agent (asks before any change)
  api.py           web API + pages
static/            index.html (app), login.html
main.py            starts everything
start.bat          one-click start for Windows
```
