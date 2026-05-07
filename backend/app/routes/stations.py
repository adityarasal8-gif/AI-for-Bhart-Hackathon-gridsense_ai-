from datetime import datetime

from fastapi import APIRouter, Query

from app.services.ev_stations import get_real_stations

router = APIRouter()


@router.get("/nearby")
async def get_nearby_stations(lat: float = Query(...), lng: float = Query(...)):
    """Get the nearest live stations from OSM."""
    stations = await get_real_stations({"lat": lat, "lng": lng})
    return stations[:3]


@router.get("/reverse-geocode")
async def reverse_geocode(lat: float, lng: float):
    """Reverse geocode a coordinate without inventing a city name if lookup fails."""
    if not (8 <= lat <= 37 and 68 <= lng <= 97):
        return {"city": None, "valid": False, "timestamp": datetime.now().isoformat()}

    try:
        import httpx

        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"https://nominatim.openstreetmap.org/reverse?lat={lat}&lon={lng}&format=json",
                headers={"User-Agent": "GridSense-AI"},
                timeout=15.0,
            )
            data = resp.json()
            address = data.get("address", {})
            city = address.get("city") or address.get("town") or address.get("state_district")
            return {"city": city, "valid": bool(city), "timestamp": datetime.now().isoformat()}
    except Exception:
        return {"city": None, "valid": False, "timestamp": datetime.now().isoformat()}
