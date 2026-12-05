"""MCP server exposing the hospital tools over streamable HTTP."""
from mcp.server.fastmcp import FastMCP

from app.config import settings
from app.tools import drugs, fhir, patients

mcp = FastMCP("hospital_mcp", host=settings.MCP_HOST, port=settings.MCP_PORT)


@mcp.tool()
def get_patient(patient_id: str) -> dict:
    """Get one patient's full record from the HOSPITAL'S INTERNAL DATABASE.
    Use only for internal IDs like MH-101 ... MH-107."""
    return patients.get_patient(patient_id)


@mcp.tool()
def list_patients(department: str | None = None, status: str | None = None) -> dict:
    """List internal hospital patients, optionally filtered by department
    (e.g. Cardiology) and/or status (Admitted, Discharged, Under observation)."""
    return patients.list_patients(department, status)


@mcp.tool()
def hospital_stats() -> dict:
    """Count internal patients by status and by department."""
    return patients.hospital_stats()


@mcp.tool()
async def search_drug(drug_name: str) -> dict:
    """Look up a medicine (generic or brand name, e.g. ibuprofen, Tylenol) on openFDA."""
    return await drugs.search_drug(drug_name)


@mcp.tool()
async def get_observations(patient_name: str) -> dict:
    """Get vitals / lab observations from the EXTERNAL public FHIR test server.
    Use when the user gives a patient NAME that is not one of our internal MH- IDs."""
    return await fhir.get_observations(patient_name)


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
