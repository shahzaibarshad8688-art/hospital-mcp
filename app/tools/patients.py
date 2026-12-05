"""Patient records: read, search, admit, update, discharge. Every change is audit-logged."""
from datetime import date, datetime

from app.config import settings
from app.database import audit, get_connection

GENDERS = {"male": "Male", "female": "Female", "other": "Other"}
BLOOD_GROUPS = {"A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"}
STATUSES = {"admitted": "Admitted", "under observation": "Under observation", "discharged": "Discharged"}

# Fields staff may change with update_patient
EDITABLE = {
    "name", "age", "gender", "blood_group", "department", "doctor", "ward", "bed",
    "diagnosis", "phone", "cnic", "address", "attendant_name", "attendant_phone",
    "notes", "status",
}


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _clean(field: str, value):
    """Validate and normalise one field. Raises ValueError with a clear message."""
    if value is None:
        return None
    if isinstance(value, str):
        value = value.strip()
        if value == "":
            return None
    if field == "name":
        if len(value) < 2:
            raise ValueError("Name is too short")
        return value.title()
    if field == "age":
        age = int(value)
        if not 0 <= age <= 130:
            raise ValueError("Age must be between 0 and 130")
        return age
    if field == "gender":
        g = GENDERS.get(str(value).lower())
        if not g:
            raise ValueError("Gender must be Male, Female or Other")
        return g
    if field == "blood_group":
        bg = str(value).upper().replace(" ", "")
        if bg not in BLOOD_GROUPS:
            raise ValueError(f"Blood group must be one of {sorted(BLOOD_GROUPS)}")
        return bg
    if field == "status":
        s = STATUSES.get(str(value).lower())
        if not s:
            raise ValueError("Status must be Admitted, Under observation or Discharged")
        return s
    return value


def _next_id(conn) -> str:
    prefix = settings.PATIENT_ID_PREFIX
    nums = [
        int(r[0][len(prefix):])
        for r in conn.execute("SELECT patient_id FROM patients WHERE patient_id LIKE ?", (prefix + "%",))
        if r[0][len(prefix):].isdigit()
    ]
    return f"{prefix}{(max(nums) + 1) if nums else 1001}"


# ---------------- read ----------------

def get_patient(patient_id: str) -> dict:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM patients WHERE patient_id = ?", (patient_id.strip().upper(),)
        ).fetchone()
    if not row:
        return {"error": f"Patient {patient_id} not found"}
    return dict(row)


def search_patients(text: str) -> dict:
    """Search by name, ID, phone, CNIC or attendant name (partial match)."""
    like = f"%{text.strip()}%"
    with get_connection() as conn:
        rows = [dict(r) for r in conn.execute(
            "SELECT patient_id, name, age, gender, department, ward, status, phone FROM patients "
            "WHERE name LIKE ? OR patient_id LIKE ? OR phone LIKE ? OR cnic LIKE ? OR attendant_name LIKE ? "
            "ORDER BY admission_date DESC LIMIT 50",
            (like, like, like, like, like),
        )]
    return {"count": len(rows), "patients": rows}


def list_patients(department: str | None = None, status: str | None = None) -> dict:
    sql = ("SELECT patient_id, name, age, gender, department, doctor, ward, bed, diagnosis, "
           "admission_date, discharge_date, status FROM patients WHERE 1=1")
    args: list = []
    if department:
        sql += " AND lower(department) = lower(?)"
        args.append(department.strip())
    if status:
        sql += " AND lower(status) = lower(?)"
        args.append(status.strip())
    with get_connection() as conn:
        rows = [dict(r) for r in conn.execute(sql + " ORDER BY admission_date DESC, patient_id DESC", args)]
    return {"count": len(rows), "patients": rows}


def hospital_stats() -> dict:
    today = date.today().isoformat()
    with get_connection() as conn:
        q = lambda sql, *a: conn.execute(sql, a).fetchall()
        return {
            "total_patients": q("SELECT COUNT(*) FROM patients")[0][0],
            "currently_admitted": q("SELECT COUNT(*) FROM patients WHERE status != 'Discharged'")[0][0],
            "admitted_today": q("SELECT COUNT(*) FROM patients WHERE admission_date = ?", today)[0][0],
            "discharged_today": q("SELECT COUNT(*) FROM patients WHERE discharge_date = ?", today)[0][0],
            "by_status": {r[0]: r[1] for r in q("SELECT status, COUNT(*) FROM patients GROUP BY status")},
            "admitted_by_department": {
                r[0]: r[1] for r in q(
                    "SELECT department, COUNT(*) FROM patients WHERE status != 'Discharged' GROUP BY department")
            },
        }


# ---------------- write ----------------

def admit_patient(
    name: str, age: int, gender: str, department: str,
    blood_group: str | None = None, doctor: str | None = None, ward: str | None = None,
    bed: str | None = None, diagnosis: str | None = None, phone: str | None = None,
    cnic: str | None = None, address: str | None = None, attendant_name: str | None = None,
    attendant_phone: str | None = None, notes: str | None = None, admission_date: str | None = None,
    performed_by: str = "system",
) -> dict:
    try:
        data = {
            "name": _clean("name", name), "age": _clean("age", age), "gender": _clean("gender", gender),
            "department": _clean("department", department), "blood_group": _clean("blood_group", blood_group),
            "doctor": _clean("doctor", doctor), "ward": _clean("ward", ward), "bed": _clean("bed", bed),
            "diagnosis": _clean("diagnosis", diagnosis), "phone": _clean("phone", phone),
            "cnic": _clean("cnic", cnic), "address": _clean("address", address),
            "attendant_name": _clean("attendant_name", attendant_name),
            "attendant_phone": _clean("attendant_phone", attendant_phone), "notes": _clean("notes", notes),
        }
        if not data["department"]:
            raise ValueError("Department is required")
        adm = admission_date or date.today().isoformat()
        date.fromisoformat(adm)
    except (ValueError, TypeError) as e:
        return {"error": str(e)}

    with get_connection() as conn:
        pid = _next_id(conn)
        now = _now()
        data.update(patient_id=pid, admission_date=adm, status="Admitted", created_at=now, updated_at=now)
        cols = ", ".join(data)
        conn.execute(f"INSERT INTO patients ({cols}) VALUES ({', '.join('?' * len(data))})", list(data.values()))
        audit(conn, performed_by, "admit", pid, f"{data['name']} -> {data['department']}")
        conn.commit()
    return {"success": True, "message": f"{data['name']} admitted with ID {pid}", "patient": get_patient(pid)}


def update_patient(patient_id: str, changes: dict, performed_by: str = "system") -> dict:
    pid = patient_id.strip().upper()
    bad = set(changes) - EDITABLE
    if bad:
        return {"error": f"These fields cannot be changed: {sorted(bad)}. Allowed: {sorted(EDITABLE)}"}
    try:
        clean = {k: _clean(k, v) for k, v in changes.items()}
    except (ValueError, TypeError) as e:
        return {"error": str(e)}
    if not clean:
        return {"error": "Nothing to change"}

    with get_connection() as conn:
        old = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (pid,)).fetchone()
        if not old:
            return {"error": f"Patient {pid} not found"}
        if clean.get("status") == "Discharged" and old["status"] != "Discharged":
            clean["discharge_date"] = date.today().isoformat()
        elif clean.get("status") and clean["status"] != "Discharged":
            clean["discharge_date"] = None
        clean["updated_at"] = _now()
        sets = ", ".join(f"{k} = ?" for k in clean)
        conn.execute(f"UPDATE patients SET {sets} WHERE patient_id = ?", [*clean.values(), pid])
        diff = "; ".join(f"{k}: {old[k]!r} -> {v!r}" for k, v in clean.items()
                         if k != "updated_at" and old[k] != v)
        audit(conn, performed_by, "update", pid, diff)
        conn.commit()
    return {"success": True, "message": f"Patient {pid} updated", "patient": get_patient(pid)}


def discharge_patient(patient_id: str, notes: str | None = None, performed_by: str = "system") -> dict:
    current = get_patient(patient_id)
    if "error" in current:
        return current
    if current["status"] == "Discharged":
        return {"error": f"Patient {current['patient_id']} is already discharged ({current.get('discharge_date')})"}
    changes = {"status": "Discharged"}
    if notes:
        changes["notes"] = ((current.get("notes") or "") + f"\n[Discharge] {notes}").strip()
    result = update_patient(patient_id, changes, performed_by)
    if result.get("success"):
        result["message"] = f"{current['name']} ({current['patient_id']}) discharged"
    return result


def recent_activity(limit: int = 100) -> dict:
    with get_connection() as conn:
        rows = [dict(r) for r in conn.execute(
            "SELECT at, username, action, patient_id, details FROM audit_log ORDER BY id DESC LIMIT ?", (limit,))]
    return {"count": len(rows), "activity": rows}
