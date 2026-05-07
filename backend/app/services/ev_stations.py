import asyncio
import math
import httpx
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from app.database import SessionLocal
from app.models import DemandLog
from app.services.station_inventory import get_persisted_stations, refresh_osm_station_inventory

class EVStationFetcher:
    """Fetches real EV charging stations from OpenStreetMap via Overpass API"""

    OVERPASS_URLS = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
        "https://overpass.openstreetmap.fr/api/interpreter",
    ]

    def __init__(self):
        self.cached_stations = None
        self.last_fetch = None
        self._refresh_task = None
    
    async def fetch_bengaluru_stations(self) -> List[Dict]:
        """Fetch EV stations in Bengaluru area using Overpass API"""
        # Check cache first (15 min TTL)
        if self.cached_stations and self.last_fetch:
            age = (datetime.now() - self.last_fetch).total_seconds()
            if age < 900:  # 15 minutes
                return self.cached_stations
        
        try:
            # Overpass query for EV charging stations in Bengaluru bbox
            bbox = "12.7,77.35,13.3,77.95"
            query = (
                f"[out:json][timeout:25];"
                f"(node[\"amenity\"=\"charging_station\"]({bbox});"
                f"way[\"amenity\"=\"charging_station\"]({bbox}););"
                f"out center;"
            )
            
            async with httpx.AsyncClient(timeout=30.0) as client:
                for overpass_url in self.OVERPASS_URLS:
                    try:
                        # Send query as URL-encoded data with proper headers
                        response = await client.post(
                            overpass_url,
                            content=f"data={query}",
                            headers={
                                "Content-Type": "application/x-www-form-urlencoded",
                                "Accept": "application/json"
                            }
                        )

                        if response.status_code != 200:
                            print(f"Overpass {overpass_url}: HTTP {response.status_code}")
                            continue

                        data = response.json()
                        stations = []

                        for element in data.get("elements", []):
                            if element.get("type") == "node" or element.get("type") == "way":
                                lat = element.get("lat") or element.get("center", {}).get("lat")
                                lon = element.get("lon") or element.get("center", {}).get("lon")

                                if lat and lon:
                                    tags = element.get("tags", {})
                                    name = tags.get("name") or tags.get("brand") or f"EV Station {element['id']}"
                                    operator = tags.get("operator") or "Unknown"

                                    stations.append({
                                        "id": element["id"],
                                        "name": name,
                                        "lat": lat,
                                        "lng": lon,
                                        "operator": operator,
                                        "source": "osm"
                                    })

                        if stations:
                            self.cached_stations = stations
                            self.last_fetch = datetime.now()
                            return stations
                    except Exception as e:
                        print(f"Overpass endpoint error {overpass_url}: {type(e).__name__}")
                        continue
                    
        except Exception as e:
            print(f"Overpass API error: {e}")
        
        return []

    def _cache_is_fresh(self, max_age_seconds: int = 900) -> bool:
        if not self.last_fetch:
            return False
        age = (datetime.now() - self.last_fetch).total_seconds()
        return age < max_age_seconds

    def refresh_cache_async(self, max_age_seconds: int = 900) -> None:
        """Trigger a background refresh without blocking request latency."""
        if self._cache_is_fresh(max_age_seconds):
            return
        if self._refresh_task and not self._refresh_task.done():
            return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        self._refresh_task = loop.create_task(self.fetch_bengaluru_stations())
    
    def get_stations_with_status(self, user_location: Optional[Dict] = None) -> List[Dict]:
        """Return the latest fetched stations with optional distance only."""
        stations = self.cached_stations or []
        
        result = []
        for station in stations:
            distance = None
            if user_location:
                distance = self._haversine_distance(
                    user_location["lat"], user_location["lng"],
                    station["lat"], station["lng"]
                )
            
            result.append({
                **station,
                "load": None,
                "capacity": None,
                "status": "UNKNOWN",
                "wait_time": None,
                "distance": round(distance, 1) if distance is not None else None,
                "source": station.get("source", "osm"),
            })
        
        # Sort by distance
        result.sort(key=lambda x: x["distance"] if x["distance"] is not None else float("inf"))
        return result
    
    def _haversine_distance(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        R = 6371
        dLat = (lat2 - lat1) * math.pi / 180
        dLon = (lon2 - lon1) * math.pi / 180
        a = math.sin(dLat/2)**2 + math.cos(lat1*math.pi/180) * math.cos(lat2*math.pi/180) * math.sin(dLon/2)**2
        return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))


# Global station fetcher
station_fetcher = EVStationFetcher()


async def get_real_stations(user_location: Optional[Dict] = None) -> List[Dict]:
    """Get persisted EV stations that were materialized from OpenStreetMap."""
    try:
        await refresh_osm_station_inventory()
    except Exception:
        pass
    return get_persisted_stations(user_location)


def calculate_route(user_lat: float, user_lng: float, station_lat: float, station_lng: float) -> Dict:
    """Calculate route using Haversine (simplified) - in production use Mapbox API"""
    distance = station_fetcher._haversine_distance(user_lat, user_lng, station_lat, station_lng)
    
    # Estimate duration (assuming 30 km/h in city)
    duration_minutes = round(distance * 2)
    
    return {
        "distance_km": round(distance, 1),
        "duration_minutes": duration_minutes,
        "geometry": {
            "type": "LineString",
            "coordinates": [[user_lng, user_lat], [station_lng, station_lat]]
        }
    }


# Demand prediction based on time series
def predict_demand(hours_ahead: int = 6) -> Dict:
    """Predict demand using recent demand logs only."""
    db = SessionLocal()
    try:
        recent_cutoff = datetime.now() - timedelta(days=7)
        logs = (
            db.query(DemandLog)
            .filter(DemandLog.timestamp >= recent_cutoff)
            .order_by(DemandLog.timestamp.asc())
            .all()
        )

        if not logs:
            return {
                "predictions": [],
                "summary": {
                    "next_6h_avg": 0,
                    "peak_hour": None,
                    "peak_value": 0,
                },
            }

        current_hour = datetime.now().hour
        demand_values = [float(log.demand_value) for log in logs]
        average_demand = sum(demand_values) / len(demand_values)
        peak_value = max(demand_values)

        predictions = []
        for h in range(hours_ahead):
            hour = (current_hour + h) % 24
            window = demand_values[max(0, len(demand_values) - (h + 6)) :]
            forecast = sum(window) / len(window) if window else average_demand
            predictions.append({
                "hour": hour,
                "predicted_demand": round(forecast, 2),
                "confidence": 0.0 if not window else 0.7,
                "timestamp": (datetime.now() + timedelta(hours=h)).isoformat(),
            })

        return {
            "predictions": predictions,
            "summary": {
                "next_6h_avg": sum(p["predicted_demand"] for p in predictions[:6]) / min(6, len(predictions)),
                "peak_hour": max(predictions, key=lambda x: x["predicted_demand"])["hour"],
                "peak_value": peak_value,
            }
        }
    finally:
        db.expunge_all()
        db.close()