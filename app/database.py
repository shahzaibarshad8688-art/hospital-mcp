"""SQLite database: zero setup. Created and seeded automatically on first use."""
import sqlite3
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
"""

SEED = [
    ("MH-101", "Bilal Hussain", 45, "Male", "A+", "Cardiology", "Dr. Nadia Qureshi", "Ward 3", "Hypertension", "2026-11-28", "Admitted"),
    ("MH-102", "Fatima Noor", 31, "Female", "B+", "Gynecology", "Dr. Saima Iqbal", "Ward 5", "Routine checkup", "2026-11-30", "Discharged"),
    ("MH-103", "Kashif Mehmood", 58, "Male", "O+", "Endocrinology", "Dr. Imran Shah", "Ward 2", "Type 2 diabetes", "2026-12-01", "Admitted"),
    ("MH-104", "Zainab Akhtar", 9, "Female", "AB-", "Pediatrics", "Dr. Farhan Ali", "Ward 1", "Dengue fever", "2026-12-02", "Admitted"),
    ("MH-105", "Rashid Latif", 72, "Male", "B-", "Orthopedics", "Dr. Ahsan Javed", "Ward 4", "Hip fracture", "2026-11-25", "Under observation"),
    ("MH-106", "Mariam Tariq", 26, "Female", "O-", "Emergency", "Dr. Nadia Qureshi", "ER", "Food poisoning", "2026-12-04", "Discharged"),
    ("MH-107", "Adeel Anwar", 39, "Male", "A-", "Pulmonology", "Dr. Kamran Butt", "Ward 2", "Asthma attack", "2026-12-03", "Admitted"),
]


def get_connection() -> sqlite3.Connection:
    db_file = Path(settings.DB_PATH)
    first_run = not db_file.exists()
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row
    if first_run:
        init_db(conn)
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.executemany(
        "INSERT OR IGNORE INTO patients VALUES (?,?,?,?,?,?,?,?,?,?,?)", SEED
    )
    conn.commit()


if __name__ == "__main__":
    with get_connection() as c:
        init_db(c)
        print("Database ready:", settings.DB_PATH)
