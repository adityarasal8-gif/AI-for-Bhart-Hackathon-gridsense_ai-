from typing import Dict, List, Optional

ZONE_CATALOG: List[Dict[str, object]] = [
    {"id": 1, "name": "Medeu", "lat": 43.1686, "lng": 77.0599, "capacity": 620.0, "zone_type": "residential", "ev_count": 740},
    {"id": 2, "name": "Almaly", "lat": 43.2567, "lng": 76.9285, "capacity": 700.0, "zone_type": "commercial", "ev_count": 1180},
    {"id": 3, "name": "Bostandyk", "lat": 43.2087, "lng": 76.8330, "capacity": 760.0, "zone_type": "industrial", "ev_count": 1520},
    {"id": 4, "name": "Auezov", "lat": 43.2235, "lng": 76.8684, "capacity": 680.0, "zone_type": "industrial", "ev_count": 1090},
    {"id": 5, "name": "Nauryzbay", "lat": 43.3008, "lng": 76.8440, "capacity": 540.0, "zone_type": "residential", "ev_count": 690},
    {"id": 6, "name": "Samal", "lat": 43.2340, "lng": 76.9555, "capacity": 650.0, "zone_type": "commercial", "ev_count": 940},
    {"id": 7, "name": "Turksib", "lat": 43.3171, "lng": 76.9500, "capacity": 730.0, "zone_type": "industrial", "ev_count": 1270},
    {"id": 8, "name": "Zhetysu", "lat": 43.3382, "lng": 76.9368, "capacity": 560.0, "zone_type": "residential", "ev_count": 470},
    {"id": 9, "name": "Alatau", "lat": 43.3722, "lng": 76.8469, "capacity": 590.0, "zone_type": "residential", "ev_count": 620},
    {"id": 10, "name": "Esentai", "lat": 43.2192, "lng": 76.8900, "capacity": 670.0, "zone_type": "commercial", "ev_count": 860},
    {"id": 11, "name": "Koktem", "lat": 43.2337, "lng": 76.9051, "capacity": 510.0, "zone_type": "residential", "ev_count": 580},
    {"id": 12, "name": "Airport Corridor", "lat": 43.3512, "lng": 77.0327, "capacity": 780.0, "zone_type": "commercial", "ev_count": 910},
]

ZONE_BY_ID: Dict[int, Dict[str, object]] = {int(zone["id"]): zone for zone in ZONE_CATALOG}


def get_zone(zone_id: int) -> Dict[str, object]:
    return ZONE_BY_ID.get(zone_id, ZONE_BY_ID[1])


def get_zone_capacity(zone_id: int) -> float:
    return float(get_zone(zone_id)["capacity"])


def get_zone_type(zone_id: int) -> str:
    return str(get_zone(zone_id)["zone_type"])


def get_zone_ev_count(zone_id: int) -> int:
    return int(get_zone(zone_id)["ev_count"])


def nearest_zone(lat: float, lng: float) -> Dict[str, object]:
    def distance_sq(zone: Dict[str, object]) -> float:
        return (float(zone["lat"]) - lat) ** 2 + (float(zone["lng"]) - lng) ** 2

    return min(ZONE_CATALOG, key=distance_sq)


def zone_names() -> List[str]:
    return [str(zone["name"]) for zone in ZONE_CATALOG]


def get_zone_by_name(name: Optional[str]) -> Dict[str, object]:
    if not name:
        return ZONE_BY_ID[1]
    lowered = name.strip().lower()
    for zone in ZONE_CATALOG:
        if str(zone["name"]).lower() == lowered:
            return zone
    return ZONE_BY_ID[1]
