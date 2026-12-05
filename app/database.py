"""SQLite database: schema, automatic upgrades, demo data and daily backups."""
import shutil
import sqlite3
from datetime import date
from pathlib import Path

from app.config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS patients (
    patient_id     TEXT PRIMARY KEY,
    name           TEXT NOT NULL,
    age            INTEGER NOT NULL,
    gender         TEXT NOT NULL,
    blood_group    TEXT,
    department     TEXT,
    doctor         TEXT,
    ward           TEXT,
    diagnosis      TEXT,
    admission_date TEXT,
    status         TEXT
);
CREATE TABLE IF NOT EXISTS users (
    username      TEXT PRIMARY KEY,
    full_name     TEXT,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'staff',
    active        INTEGER NOT NULL DEFAULT 1,
    created_at    TEXT DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS audit_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    at         TEXT DEFAULT (datetime('now','localtime')),
    username   TEXT,
    action     TEXT,
    patient_id TEXT,
    details    TEXT
);
"""

# Columns added after the first version. Old databases get them automatically.
EXTRA_PATIENT_COLUMNS = {
    "phone": "TEXT",
    "cnic": "TEXT",
    "address": "TEXT",
    "attendant_name": "TEXT",
    "attendant_phone": "TEXT",
    "bed": "TEXT",
    "discharge_date": "TEXT",
    "notes": "TEXT",
    "created_at": "TEXT",
    "updated_at": "TEXT",
}

DEMO_PATIENTS = [
    ("MH-101", "Bilal Hussain", 45, "Male", "A+", "Cardiology", "Dr. Nadia Qureshi", "Ward 3", "Hypertension", "2026-11-28", "Admitted"),
    ("MH-102", "Fatima Noor", 31, "Female", "B+", "Gynecology", "Dr. Saima Iqbal", "Ward 5", "Routine checkup", "2026-11-30", "Discharged"),
    ("MH-103", "Kashif Mehmood", 58, "Male", "O+", "Endocrinology", "Dr. Imran Shah", "Ward 2", "Type 2 diabetes", "2026-12-01", "Admitted"),
    ("MH-104", "Zainab Akhtar", 9, "Female", "AB-", "Pediatrics", "Dr. Farhan Ali", "Ward 1", "Dengue fever", "2026-12-02", "Admitted"),
    ("MH-105", "Rashid Latif", 72, "Male", "B-", "Orthopedics", "Dr. Ahsan Javed", "Ward 4", "Hip fracture", "2026-11-25", "Under observation"),
    ("MH-106", "Mariam Tariq", 26, "Female", "O-", "Emergency", "Dr. Nadia Qureshi", "ER", "Food poisoning", "2026-12-04", "Discharged"),
    ("MH-107", "Adeel Anwar", 39, "Male", "A-", "Pulmonology", "Dr. Kamran Butt", "Ward 2", "Asthma attack", "2026-12-03", "Admitted"),
]

_initialized = False


def get_connection() -> sqlite3.Connection:
    global _initialized
    conn = sqlite3.connect(settings.DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")  # safe for several users at once
    if not _initialized:
        init_db(conn)
        _initialized = True
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    existing = {r["name"] for r in conn.execute("PRAGMA table_info(patients)")}
    for col, typ in EXTRA_PATIENT_COLUMNS.items():
        if col not in existing:
            conn.execute(f"ALTER TABLE patients ADD COLUMN {col} {typ}")
    if settings.SEED_DEMO_DATA:
        empty = conn.execute("SELECT COUNT(*) FROM patients").fetchone()[0] == 0
        if empty:
            conn.executemany(
                "INSERT INTO patients (patient_id,name,age,gender,blood_group,department,"
                "doctor,ward,diagnosis,admission_date,status) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                DEMO_PATIENTS,
            )
    conn.commit()


def audit(conn: sqlite3.Connection, username: str, action: str, patient_id: str | None, details: str = "") -> None:
    conn.execute(
        "INSERT INTO audit_log (username, action, patient_id, details) VALUES (?,?,?,?)",
        (username, action, patient_id, details),
    )


def backup_database() -> str | None:
    """Copy the database to backups/hospital-YYYY-MM-DD.db (once a day) and prune old ones."""
    src = Path(settings.DB_PATH)
    if not src.exists():
        return None
    folder = Path(settings.BACKUP_DIR)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"hospital-{date.today().isoformat()}.db"
    with sqlite3.connect(src) as s, sqlite3.connect(target) as t:
        s.backup(t)  # consistent copy even while the app is running
    for old in sorted(folder.glob("hospital-*.db"))[: -settings.BACKUP_KEEP]:
        old.unlink()
    return str(target)


if __name__ == "__main__":
    get_connection().close()
    print("Database ready:", settings.DB_PATH)
