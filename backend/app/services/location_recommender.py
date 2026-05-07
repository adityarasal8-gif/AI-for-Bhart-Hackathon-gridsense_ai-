from sqlalchemy.orm import Session
from sklearn.cluster import KMeans
import numpy as np
from app.database import SessionLocal
from app.models import Zone, ChargingStation, ChargingSession
from app.services.demand_predictor import DemandPredictor
from typing import List, Dict, Tuple
from datetime import datetime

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
        """Recommend zones for new charging stations"""
        db = SessionLocal()
        predictor = DemandPredictor()
        try:
            zones = db.query(Zone).all()
            recommendations = []

            for zone in zones:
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

                for latitude, longitude, cluster_size in hotspots:
                    hotspot_multiplier = 1 + (cluster_size / max(len(sessions), 1))
                    score = base_score * hotspot_multiplier
                    if score <= 0:
                        continue

                    recommendations.append({
                        "zone_id": zone.id,
                        "zone_name": zone.name,
                        "score": round(score, 2),
                        "latitude": round(latitude, 6),
                        "longitude": round(longitude, 6),
                        "cluster_size": int(cluster_size),
                        "justification": (
                            f"High demand ({demand:.1f} kW) with {cluster_size} clustered sessions, "
                            f"growth rate {growth_rate:.1f}, grid stress {grid_stress:.2f}"
                        )
                    })

            # Fallback: if sparse/empty session history produces no scored hotspots,
            # surface practical demand-based recommendations so planning is never blank.
            if not recommendations:
                for zone in zones:
                    stations = db.query(ChargingStation).filter(ChargingStation.zone_id == zone.id).all()
                    stations_count = len(stations)
                    total_capacity = sum(float(s.capacity or 0) for s in stations)
                    current_load = sum(float(s.current_load or 0) for s in stations)
                    utilization = current_load / max(total_capacity, 1)

                    peak_hour = datetime.now().replace(hour=20, minute=0, second=0, microsecond=0)
                    demand, confidence, _ = predictor.predict_demand(zone.id, peak_hour)
                    demand_per_station = demand / max(stations_count, 1)
                    score = (demand_per_station * 0.9) + (utilization * 40) + (confidence * 20)

                    recommendations.append({
                        "zone_id": zone.id,
                        "zone_name": zone.name,
                        "score": round(float(score), 2),
                        "latitude": round(float(zone.lat_center or 0), 6),
                        "longitude": round(float(zone.lng_center or 0), 6),
                        "cluster_size": 0,
                        "justification": (
                            f"Fallback planning from live demand ({demand:.1f} kW), "
                            f"utilization {utilization:.2f}, confidence {confidence:.2f}"
                        )
                    })

            recommendations.sort(key=lambda x: x['score'], reverse=True)
            return recommendations[:5]

        finally:
            db.expunge_all()
            db.close()