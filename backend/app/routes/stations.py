import asyncio
from datetime import datetime

from fastapi import APIRouter, Query
import httpx

from app.services.ev_stations import get_real_stations

router = APIRouter()

async def simulate_stations():
    """
    Keep the OSM station cache warm in the background so dashboard loads do not
    wait on Overpass for every request.
    """
    while True:
        try:
            await get_real_stations()
            await asyncio.sleep(1800)
        except Exception:
            await asyncio.sleep(120)


@router.get("/nearby")
async def get_nearby_stations(
    lat: float = Query(...),
    lng: float = Query(...),
    limit: int = Query(default=24, ge=20, le=32),
):
    """Return 20-32 real OSM stations near the requested Almaty location."""
    stations = await get_real_stations({"lat": lat, "lng": lng})
    nearby = stations[:limit]

    best_option = None
    if nearby:
        best_option = min(
            nearby,
            key=lambda station: station.get("wait_time", 0) + (station.get("distance", 0) * 3.5),
        )["id"]

    payload = []
    for station in nearby:
        payload.append(
            {
                "id": station["id"],
                "name": station["name"],
                "lat": station["lat"],
                "lng": station["lng"],
                "current_load": station.get("load"),
                "capacity": station.get("capacity"),
                "status": station.get("status"),
                "recommendation_flag": station.get("status") != "RED",
                "distance_km": station.get("distance"),
                "queue_time": station.get("wait_time"),
                "predicted_peak_time": "19:00",
                "recommendation": (
                    "High priority expansion candidate"
                    if station.get("status") == "RED"
                    else "Best immediate charging option"
                    if station["id"] == best_option
                    else "Usable fallback station"
                ),
                "is_best_option": station["id"] == best_option,
            }
        )

    return payload


@router.get("/reverse-geocode")
async def reverse_geocode(lat: float, lng: float):
    """Reverse geocode a coordinate without inventing a city name if lookup fails."""
    if not (8 <= lat <= 37 and 68 <= lng <= 97):
        return {"city": None, "valid": False, "timestamp": datetime.now().isoformat()}

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"https://nominatim.openstreetmap.org/reverse?lat={lat}&lon={lng}&format=json",
                headers={"User-Agent": "GridSense-AI"},
            )
            data = resp.json()
            address = data.get("address", {})
            city = address.get("city") or address.get("town") or address.get("state_district")
            return {"city": city, "valid": bool(city), "timestamp": datetime.now().isoformat()}
    except Exception:
        return {"city": None, "valid": False, "timestamp": datetime.now().isoformat()}
    except Exception:
        return {"city": None, "valid": False, "timestamp": datetime.now().isoformat()}
