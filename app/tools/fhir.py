"""Vitals / lab observations from a public FHIR R4 test server."""
import httpx

from app.config import settings


async def get_observations(patient_name: str, count: int = 5) -> dict:
    base = settings.FHIR_BASE_URL
    async with httpx.AsyncClient(timeout=30) as client:
        p = await client.get(f"{base}/Patient", params={"name": patient_name, "_count": 1})
        if p.status_code != 200:
            return {"error": f"FHIR patient search failed for: {patient_name}"}
        entries = p.json().get("entry", [])
        if not entries:
            return {"error": f"No FHIR patient found for: {patient_name}"}
        fhir_id = entries[0]["resource"]["id"]

        o = await client.get(
            f"{base}/Observation",
            params={"patient": fhir_id, "_count": count, "_sort": "-date"},
        )
        if o.status_code != 200:
            return {"error": "Failed to fetch observations"}

    observations = []
    for e in o.json().get("entry", []):
        r = e["resource"]
        code = r.get("code", {})
        name = code.get("text") or (code.get("coding") or [{}])[0].get("display", "Unknown")
        qty = r.get("valueQuantity", {})
        observations.append({
            "observation": name,
            "value": qty.get("value", r.get("valueString")),
            "unit": qty.get("unit"),
            "date": r.get("effectiveDateTime", "N/A"),
        })

    if not observations:
        return {"error": f"No observations found for: {patient_name}"}
    return {"patient_name": patient_name, "fhir_patient_id": fhir_id, "observations": observations}
