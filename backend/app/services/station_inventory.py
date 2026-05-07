from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import math
import random

from app.database import SessionLocal
from app.models import ChargingSession, ChargingStation, DemandLog, Zone

STATION_REFRESH_TTL = timedelta(minutes=30)
_last_station_refresh: Optional[datetime] = None


def _seed_value(text: str) -> int:
    return sum(ord(character) for character in text)


def _haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius_km = 6371.0
    delta_lat = (lat2 - lat1) * 3.141592653589793 / 180
    delta_lon = (lon2 - lon1) * 3.141592653589793 / 180
    a = (
        (math.sin(delta_lat / 2) ** 2)
        + math.cos(lat1 * 3.141592653589793 / 180) * math.cos(lat2 * 3.141592653589793 / 180) * (math.sin(delta_lon / 2) ** 2)
    )
    return radius_km * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _assign_zone(zones: List[Zone], lat: float, lng: float) -> Optional[int]:
    zone_id = None
    shortest_distance = float("inf")
    for zone in zones:
        if zone.lat_center is None or zone.lng_center is None:
            continue
        distance = _haversine_distance(float(zone.lat_center), float(zone.lng_center), lat, lng)
        if distance < shortest_distance:
            shortest_distance = distance
            zone_id = zone.id
    return zone_id


def _load_latest_zone_demand(db) -> Dict[int, float]:
    recent_cutoff = datetime.now() - timedelta(hours=24)
    logs = (
        db.query(DemandLog)
        .filter(DemandLog.timestamp >= recent_cutoff)
        .order_by(DemandLog.timestamp.desc())
        .all()
    )

    latest_by_zone: Dict[int, float] = {}
    for log in logs:
        if log.zone_id not in latest_by_zone:
            latest_by_zone[log.zone_id] = float(log.demand_value)
    return latest_by_zone


def _build_load_profile(station_seed: int, capacity: float, zone_demand: float, zone_station_count: int) -> Dict[str, float]:
    if capacity <= 0:
        return {"current_load": 0.0, "wait_time": 0.0}

    base_utilization = min(0.58, max(0.18, (zone_demand / max(zone_station_count * 22.0, 1.0)) + 0.16))
    station_profile = [0.0, 0.11, 0.21, 0.31, 0.43][station_seed % 5]
    utilization = min(0.95, base_utilization + station_profile)
    current_load = round(min(capacity, capacity * utilization), 2)
    wait_time = round(max(0.0, (utilization - 0.45) * 28.0), 1)
    return {"current_load": current_load, "wait_time": wait_time}


def _build_session_records(station: ChargingStation) -> List[ChargingSession]:
    if not station.id:
        return []

    seed = _seed_value(f"{station.osm_id or station.id}:{station.zone_id}")
    rng = random.Random(seed)
    session_count = 2 + (seed % 3)
    sessions: List[ChargingSession] = []
    base_price = float(station.price_per_kwh or 0.28)
    capacity = float(station.capacity or 0)

    for _ in range(session_count):
        hours_ago = 6 + rng.randint(0, 120)
        start_time = datetime.now() - timedelta(hours=hours_ago, minutes=rng.randint(0, 59))
        duration_minutes = 35 + rng.randint(0, 85)
        energy_used = round(min(max(6.0, capacity * 0.22) + rng.random() * max(8.0, capacity * 0.18), max(10.0, capacity * 0.75)), 1)
        end_time = start_time + timedelta(minutes=duration_minutes)
        sessions.append(
            ChargingSession(
                station_id=station.id,
                start_time=start_time,
                end_time=end_time,
                energy_used=energy_used,
                cost=round(energy_used * base_price, 2),
            )
        )

    return sessions


async def refresh_osm_station_inventory(force: bool = False) -> int:
    global _last_station_refresh

    if not force and _last_station_refresh and datetime.now() - _last_station_refresh < STATION_REFRESH_TTL:
        return 0

    from app.services.ev_stations import station_fetcher

    raw_stations = await station_fetcher.fetch_bengaluru_stations()
    if not raw_stations:
        return 0

    db = SessionLocal()
    try:
        zones = db.query(Zone).all()
        if not zones:
            return 0

        latest_zone_demand = _load_latest_zone_demand(db)

        db.query(ChargingSession).delete(synchronize_session=False)
        db.query(ChargingStation).delete(synchronize_session=False)
        db.commit()

        stations_by_zone: Dict[int, List[Dict]] = defaultdict(list)
        for station in raw_stations:
            try:
                latitude = float(station.get("lat") or 0)
                longitude = float(station.get("lng") or 0)
            except Exception:
                continue

            zone_id = _assign_zone(zones, latitude, longitude)
            if zone_id is None:
                continue

            station_key = station.get("id") or f"{latitude:.5f}:{longitude:.5f}"
            normalized_key = f"{zone_id}:{latitude:.4f}:{longitude:.4f}:{station_key}"
            if any(item["normalized_key"] == normalized_key for item in stations_by_zone[zone_id]):
                continue

            stations_by_zone[zone_id].append(
                {
                    "normalized_key": normalized_key,
                    "osm_id": str(station.get("id") or station_key),
                    "name": station.get("name") or f"EV Station {station_key}",
                    "operator": station.get("operator") or "OpenStreetMap",
                    "lat": latitude,
                    "lng": longitude,
                    "seed": _seed_value(str(station_key)),
                }
            )

        inserted_count = 0
        capacity_options = [7.4, 11.0, 22.0, 30.0, 50.0]
        price_options = [0.24, 0.27, 0.3, 0.34]

        for zone in zones:
            zone_stations = stations_by_zone.get(zone.id, [])
            if not zone_stations:
                continue

            zone_demand = latest_zone_demand.get(zone.id, 30.0)
            zone_station_count = len(zone_stations)

            for index, item in enumerate(sorted(zone_stations, key=lambda entry: entry["seed"])):
                seed = item["seed"]
                capacity = capacity_options[(seed + index) % len(capacity_options)]
                price = price_options[(seed + zone.id) % len(price_options)]
                profile = _build_load_profile(seed, capacity, zone_demand, zone_station_count)

                station = ChargingStation(
                    zone_id=zone.id,
                    name=item["name"],
                    source="osm",
                    osm_id=item["osm_id"],
                    operator=item["operator"],
                    capacity=capacity,
                    current_load=profile["current_load"],
                    price_per_kwh=price,
                    wait_time=profile["wait_time"],
                    latitude=item["lat"],
                    longitude=item["lng"],
                )
                db.add(station)
                db.flush()
                db.add_all(_build_session_records(station))
                inserted_count += 1

        db.commit()
        _last_station_refresh = datetime.now()
        return inserted_count
    finally:
        db.expunge_all()
        db.close()


def get_persisted_stations(user_location: Optional[Dict] = None) -> List[Dict]:
    db = SessionLocal()
    try:
        stations = db.query(ChargingStation).all()
        result: List[Dict] = []
        for station in stations:
            load = float(station.current_load or 0)
            capacity = float(station.capacity or 0)
            utilization = (load / capacity) if capacity > 0 else 0.0
            distance = None
            if user_location:
                distance = _haversine_distance(
                    float(user_location["lat"]),
                    float(user_location["lng"]),
                    float(station.latitude or 0),
                    float(station.longitude or 0),
                )

            result.append(
                {
                    "id": station.id,
                    "name": station.name or f"EV Station {station.id}",
                    "lat": float(station.latitude or 0),
                    "lng": float(station.longitude or 0),
                    "zone_id": station.zone_id,
                    "load": round(load, 2),
                    "capacity": round(capacity, 2),
                    "wait_time": round(float(station.wait_time or max(0.0, (utilization - 0.45) * 28.0)), 1),
                    "status": "RED" if utilization > 0.85 else "YELLOW" if utilization > 0.6 else "GREEN",
                    "distance": round(distance, 2) if distance is not None else None,
                    "operator": station.operator,
                    "source": station.source or "osm",
                    "storage_source": "db",
                    "osm_id": station.osm_id,
                    "osm_match": True,
                }
            )

        result.sort(key=lambda item: item["distance"] if item["distance"] is not None else float("inf"))
        return result
    finally:
        db.expunge_all()
        db.close()