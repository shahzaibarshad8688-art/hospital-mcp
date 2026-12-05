"""Tools that read the hospital's own (internal) patient database."""
from app.database import get_connection


def get_patient(patient_id: str) -> dict:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM patients WHERE patient_id = ?", (patient_id.strip().upper(),)
        ).fetchone()
    if not row:
        return {"error": f"Patient {patient_id} not found"}
    return dict(row)


def list_patients(department: str | None = None, status: str | None = None) -> dict:
    sql, args = "SELECT patient_id, name, department, status FROM patients WHERE 1=1", []
    if department:
        sql += " AND lower(department) = lower(?)"
        args.append(department)
    if status:
        sql += " AND lower(status) = lower(?)"
        args.append(status)
    with get_connection() as conn:
        rows = [dict(r) for r in conn.execute(sql + " ORDER BY patient_id", args)]
    return {"count": len(rows), "patients": rows}


def hospital_stats() -> dict:
    with get_connection() as conn:
        by_status = conn.execute(
            "SELECT status, COUNT(*) AS n FROM patients GROUP BY status"
        ).fetchall()
        by_dept = conn.execute(
            "SELECT department, COUNT(*) AS n FROM patients GROUP BY department"
        ).fetchall()
    return {
        "by_status": {r["status"]: r["n"] for r in by_status},
        "by_department": {r["department"]: r["n"] for r in by_dept},
    }
