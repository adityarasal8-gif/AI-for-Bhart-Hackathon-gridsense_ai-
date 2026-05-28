from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Tuple

import numpy as np
from sqlalchemy.orm import Session
from sklearn.cluster import KMeans

from app.database import SessionLocal
from app.models import Zone, ChargingStation, ChargingSession
from app.services.demand_predictor import DemandPredictor, predict_demand
from app.services.simulation_engine import generate_current_state, get_registered_stations
from app.services.zone_catalog import get_zone, nearest_zone

class LocationRecommender:
    def _zone_hotspots(self, zone: Zone, sessions: List[ChargingSession]) -> List[Tuple[float, float, int]]:
        points = []
        weights = []

        for session in sessions:
            station = session.station
            latitude = getattr(station, 'latitude', None)
            longitude = getattr(station, 'longitude', None)
            if latitude is None or longitude is None:
                continue
            points.append([float(latitude), float(longitude)])
            weights.append(float(session.energy_used or 1.0))

        if not points:
            return [(float(zone.lat_center or 0), float(zone.lng_center or 0), 0)]

        if len(points) < 3:
            center = np.mean(points, axis=0)
            return [(float(center[0]), float(center[1]), len(points))]

        cluster_count = min(3, max(1, len(points) // 8))
        kmeans = KMeans(n_clusters=cluster_count, random_state=42, n_init=10)
        labels = kmeans.fit_predict(points, sample_weight=weights)

        hotspots = []
        for cluster_id, center in enumerate(kmeans.cluster_centers_):
            cluster_size = int(np.sum(labels == cluster_id))
            hotspots.append((float(center[0]), float(center[1]), cluster_size))

        return sorted(hotspots, key=lambda item: item[2], reverse=True)

    def recommend_new_stations(self) -> List[Dict]:
        """
        Score real OSM station coordinates for expansion priority.
        The frontend expects the legacy recommendation fields; we keep them and add
        map-friendly coordinates plus station-level fallback metadata.
        """
        recommendations: List[Dict] = []
        db = SessionLocal()
        try:
            zones = db.query(Zone).all()
            predictor = DemandPredictor()

            for zone in zones:
                zone_label = str(get_zone(int(zone.id)).get("name", zone.name))
                sessions_query = db.query(ChargingSession).join(ChargingSession.station).filter(
                    ChargingSession.station.has(zone_id=zone.id)
                )
                sessions = sessions_query.all()

                stations = db.query(ChargingStation).filter(ChargingStation.zone_id == zone.id).all()
                stations_count = len(stations)

                peak_hour = datetime.now().replace(hour=20, minute=0, second=0, microsecond=0)
                demand, confidence, _ = predictor.predict_demand(zone.id, peak_hour)

                demand_density = demand / max(stations_count, 1)
                growth_rate = min(len(sessions) / max(stations_count, 1), 10)

                total_capacity = sum(float(s.capacity or 0) for s in stations)
                current_load = sum(float(s.current_load or 0) for s in stations)
                utilization = current_load / max(total_capacity, 1)
                grid_stress = max(0, utilization - 0.8)

                base_score = demand_density * growth_rate * (1 - grid_stress)
                hotspots = self._zone_hotspots(zone, sessions)

                for index, (latitude, longitude, cluster_size) in enumerate(hotspots, start=1):
                    hotspot_multiplier = 1 + (cluster_size / max(len(sessions), 1))
                    score = base_score * hotspot_multiplier
                    if score <= 0:
                        continue

                    status = "RED" if utilization > 0.85 else "YELLOW" if utilization > 0.6 else "GREEN"
                    station_id = int(zone.id) * 100 + index

                    recommendations.append(
                        {
                            "station_id": station_id,
                            "zone_id": zone.id,
                            "zone_name": zone_label,
                            "name": f"{zone_label} hotspot {index}",
                            "lat": round(latitude, 6),
                            "lng": round(longitude, 6),
                            "latitude": round(latitude, 6),
                            "longitude": round(longitude, 6),
                            "cluster_size": int(cluster_size),
                            "score": round(score, 2),
                            "grid_stress_score": round(score, 2),
                            "predicted_demand": round(demand, 2),
                            "wait_time": round(max(0.0, (utilization - 0.5) * 24.0), 1),
                            "capacity": round(total_capacity, 2),
                            "status": status,
                            "operator": "Almaty Energy",
                            "justification": (
                                f"High demand ({demand:.1f} kW) with {cluster_size} clustered sessions, "
                                f"growth rate {growth_rate:.1f}, grid stress {grid_stress:.2f}"
                            ),
                        }
                    )

            if not recommendations:
                for zone in zones:
                    zone_label = str(get_zone(int(zone.id)).get("name", zone.name))
                    stations = db.query(ChargingStation).filter(ChargingStation.zone_id == zone.id).all()
                    stations_count = len(stations)
                    total_capacity = sum(float(s.capacity or 0) for s in stations)
                    current_load = sum(float(s.current_load or 0) for s in stations)
                    utilization = current_load / max(total_capacity, 1)

                    peak_hour = datetime.now().replace(hour=20, minute=0, second=0, microsecond=0)
                    demand, confidence, _ = predictor.predict_demand(zone.id, peak_hour)
                    demand_per_station = demand / max(stations_count, 1)
                    score = (demand_per_station * 0.9) + (utilization * 40) + (confidence * 20)

                    recommendations.append(
                        {
                            "station_id": int(zone.id) * 100,
                            "zone_id": zone.id,
                            "zone_name": zone_label,
                            "name": f"{zone_label} fallback",
                            "lat": round(float(zone.lat_center or 0), 6),
                            "lng": round(float(zone.lng_center or 0), 6),
                            "latitude": round(float(zone.lat_center or 0), 6),
                            "longitude": round(float(zone.lng_center or 0), 6),
                            "cluster_size": 0,
                            "score": round(float(score), 2),
                            "grid_stress_score": round(float(score), 2),
                            "predicted_demand": round(demand, 2),
                            "wait_time": round(max(0.0, (utilization - 0.5) * 24.0), 1),
                            "capacity": round(total_capacity, 2),
                            "status": "RED" if utilization > 0.85 else "YELLOW" if utilization > 0.6 else "GREEN",
                            "operator": "Almaty Energy",
                            "justification": (
                                f"Fallback planning from live demand ({demand:.1f} kW), "
                                f"utilization {utilization:.2f}, confidence {confidence:.2f}"
                            ),
                        }
                    )

        finally:
            db.expunge_all()
            db.close()

        if not recommendations:
            stations = get_registered_stations()
            if stations:
                evening_peak = datetime.now().replace(hour=19, minute=0, second=0, microsecond=0)
                for station in stations:
                    state = generate_current_state(station, evening_peak)
                    predicted_demand = predict_demand(int(station["id"]), evening_peak)
                    capacity = float(state["capacity"])
                    wait_time = float(state["wait_time"])
                    utilization = predicted_demand / max(capacity, 1.0)
                    zone_meta = nearest_zone(float(station["lat"]), float(station["lng"]))

                    grid_stress_score = round(
                        (predicted_demand * 0.52) + (wait_time * 7.5) + (utilization * 120.0),
                        2,
                    )

                    recommendations.append(
                        {
                            "station_id": int(station["id"]),
                            "zone_id": int(zone_meta["id"]),
                            "zone_name": str(zone_meta["name"]),
                            "name": str(station["name"]),
                            "lat": float(station["lat"]),
                            "lng": float(station["lng"]),
                            "latitude": float(station["lat"]),
                            "longitude": float(station["lng"]),
                            "cluster_size": 0,
                            "score": grid_stress_score,
                            "grid_stress_score": grid_stress_score,
                            "predicted_demand": round(predicted_demand, 2),
                            "wait_time": round(wait_time, 1),
                            "capacity": round(capacity, 1),
                            "status": state["status"],
                            "operator": station.get("operator", "Unknown"),
                            "justification": (
                                f"{station['name']} is projected at {predicted_demand:.0f} kW near 7 PM "
                                f"with ~{wait_time:.0f} min wait and {utilization * 100:.0f}% utilization."
                            ),
                        }
                    )

        recommendations.sort(key=lambda item: item.get("grid_stress_score", item.get("score", 0)), reverse=True)
        return recommendations[:24]
