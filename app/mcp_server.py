"""MCP server exposing the hospital tools over streamable HTTP (localhost only)."""
from mcp.server.fastmcp import FastMCP

from app.config import settings
from app.tools import drugs, fhir, patients

mcp = FastMCP("hospital_mcp", host=settings.MCP_HOST, port=settings.MCP_PORT)


# ---------------- read ----------------

@mcp.tool()
def get_patient(patient_id: str) -> dict:
    """Get one patient's full record from the hospital database by ID (e.g. MH-1001)."""
    return patients.get_patient(patient_id)


@mcp.tool()
def search_patients(text: str) -> dict:
    """Find patients by (part of) name, patient ID, phone number, CNIC or attendant name.
    Use this when the user gives a name instead of an ID."""
    return patients.search_patients(text)


@mcp.tool()
def list_patients(department: str | None = None, status: str | None = None) -> dict:
    """List patients, optionally filtered by department (e.g. Cardiology) and/or
    status (Admitted, Under observation, Discharged)."""
    return patients.list_patients(department, status)


@mcp.tool()
def hospital_stats() -> dict:
    """Hospital counts: total, currently admitted, admitted/discharged today,
    by status and admitted patients per department."""
    return patients.hospital_stats()


# ---------------- write ----------------

@mcp.tool()
def admit_patient(
    name: str, age: int, gender: str, department: str,
    blood_group: str | None = None, doctor: str | None = None, ward: str | None = None,
    bed: str | None = None, diagnosis: str | None = None, phone: str | None = None,
    cnic: str | None = None, address: str | None = None, attendant_name: str | None = None,
    attendant_phone: str | None = None, notes: str | None = None,
    performed_by: str = "system",
) -> dict:
    """Admit a NEW patient. Required: name, age, gender (Male/Female/Other), department.
    Everything else is optional. A new patient ID is generated automatically.
    Never invent values the user did not give."""
    return patients.admit_patient(
        name=name, age=age, gender=gender, department=department, blood_group=blood_group,
        doctor=doctor, ward=ward, bed=bed, diagnosis=diagnosis, phone=phone, cnic=cnic,
        address=address, attendant_name=attendant_name, attendant_phone=attendant_phone,
        notes=notes, performed_by=performed_by,
    )


@mcp.tool()
def update_patient(patient_id: str, changes: dict, performed_by: str = "system") -> dict:
    """Change fields of an existing patient, e.g. {"ward": "Ward 4", "doctor": "Dr. Ali"}.
    Allowed fields: name, age, gender, blood_group, department, doctor, ward, bed,
    diagnosis, phone, cnic, address, attendant_name, attendant_phone, notes, status."""
    return patients.update_patient(patient_id, changes, performed_by)


@mcp.tool()
def discharge_patient(patient_id: str, notes: str | None = None, performed_by: str = "system") -> dict:
    """Discharge a patient (sets status Discharged and today's discharge date)."""
    return patients.discharge_patient(patient_id, notes, performed_by)


# ---------------- external ----------------

@mcp.tool()
async def search_drug(drug_name: str) -> dict:
    """Look up a medicine (generic or brand name, e.g. ibuprofen, Tylenol) on openFDA (US data)."""
    return await drugs.search_drug(drug_name)


if settings.ENABLE_FHIR_DEMO:

    @mcp.tool()
    async def get_observations(patient_name: str) -> dict:
        """DEMO ONLY: vitals/labs from the public FHIR *test* server (not our patients)."""
        return await fhir.get_observations(patient_name)


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
