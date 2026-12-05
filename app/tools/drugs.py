"""Drug label lookup from the public openFDA API."""
import httpx

from app.config import settings


def _first(value, default="N/A"):
    return value[0] if isinstance(value, list) and value else default


async def search_drug(drug_name: str) -> dict:
    url = f"{settings.OPENFDA_BASE_URL}/drug/label.json"
    query = f'openfda.generic_name:"{drug_name}" OR openfda.brand_name:"{drug_name}"'
    async with httpx.AsyncClient(timeout=20) as client:
        res = await client.get(url, params={"search": query, "limit": 1})
    if res.status_code != 200:
        return {"error": f"No openFDA data found for drug: {drug_name}"}

    result = res.json()["results"][0]
    fda = result.get("openfda", {})
    return {
        "generic_name": _first(fda.get("generic_name"), "Unknown"),
        "brand_name": _first(fda.get("brand_name"), "Unknown"),
        "manufacturer": _first(fda.get("manufacturer_name"), "Unknown"),
        "route": _first(fda.get("route"), "Unknown"),
        "purpose": _first(result.get("purpose") or result.get("indications_and_usage"))[:400],
        "warnings": _first(result.get("warnings"))[:500],
    }
