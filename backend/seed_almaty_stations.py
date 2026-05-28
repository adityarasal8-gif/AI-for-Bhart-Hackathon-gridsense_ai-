import asyncio
import random
from datetime import datetime, timedelta
from app.database import SessionLocal, engine, Base
from app.models import Zone, ChargingStation, ChargingSession, DemandLog
from app.services.ev_stations import EVStationFetcher
from app.services.demand_predictor import DemandPredictor
from app.services.zone_catalog import get_zone_type, get_zone_ev_count

async def seed_stations():
    db = SessionLocal()
    try:
        print("Clearing old station and demand data...")
        db.query(DemandLog).delete()
        db.query(ChargingSession).delete()
        db.query(ChargingStation).delete()
        db.commit()

        zones = db.query(Zone).all()
        zone_dict = {z.id: z for z in zones}
        zone_list = list(zones)
        if not zone_list:
            print("No zones found. Run seed_almaty_zones.py first.")
            return

        print("Fetching real Almaty charging stations from OSM...")
        fetcher = EVStationFetcher()
        osm_stations = await fetcher.fetch_almaty_stations()

        print(f"Found {len(osm_stations)} stations. Saving to database...")
        db_stations = []
        for s in osm_stations:
            # Generate realistic synthetic properties
            capacity = random.choice([22, 50, 120, 150])
            load = random.uniform(capacity * 0.1, capacity * 0.8)
            wait_time = max(0, random.gauss(5, 10)) if load / capacity > 0.6 else 0
            
            station = ChargingStation(
                zone_id=s.get("zone_id", zone_list[0].id),
                name=s["name"],
                source="osm",
                osm_id=str(s["id"]),
                operator=s.get("operator", "Unknown"),
                capacity=capacity,
                current_load=load,
                price_per_kwh=random.choice([0.25, 0.35, 0.45]),
                wait_time=wait_time,
                latitude=s["lat"],
                longitude=s["lng"]
            )
            db.add(station)
            db_stations.append(station)
        
        db.commit()
        for station in db_stations:
            db.refresh(station)

        print("Creating historical charging sessions and demand logs (30 days)...")
        base_date = datetime.now() - timedelta(days=30)
        
        # We will use bulk operations to speed this up
        demand_logs = []
        sessions = []

        for day in range(30):
            current_date = base_date + timedelta(days=day)
            is_weekend = current_date.weekday() >= 5
            
            # Sessions
            for station in db_stations:
                num_sessions = random.randint(1, 4)
                for _ in range(num_sessions):
                    start_hour = random.randint(6, 22)
                    start_time = current_date.replace(hour=start_hour, minute=random.randint(0, 59))
                    duration_hours = random.uniform(0.5, 3.0)
                    end_time = start_time + timedelta(hours=duration_hours)
                    energy_used = random.uniform(10, min(station.capacity * duration_hours, 80))
                    sessions.append(ChargingSession(
                        station_id=station.id,
                        start_time=start_time,
                        end_time=end_time,
                        energy_used=energy_used,
                        cost=energy_used * station.price_per_kwh
                    ))

            # Demand Logs
            for zone in zones:
                z_type = get_zone_type(zone.id)
                z_ev_count = get_zone_ev_count(zone.id)
                zone_multiplier = 1.0
                if z_type == "commercial":
                    zone_multiplier = 0.6 if is_weekend else 1.2
                elif z_type == "industrial":
                    zone_multiplier = 0.4 if is_weekend else 1.3
                else: # residential
                    zone_multiplier = 1.2 if is_weekend else 0.9

                for hour in range(24):
                    timestamp = current_date.replace(hour=hour, minute=0, second=0, microsecond=0)
                    base_demand = z_ev_count * 0.15 * zone_multiplier
                    
                    if z_type == "residential":
                        if 18 <= hour <= 23:
                            base_demand *= 1.8
                        elif 0 <= hour <= 6:
                            base_demand *= 1.4
                    else:
                        if 8 <= hour <= 18:
                            base_demand *= 1.6
                        if 12 <= hour <= 14:
                            base_demand *= 1.2

                    demand = base_demand + random.gauss(0, base_demand * 0.1)
                    # We don't have zone.capacity in the DB model, so let's use z_ev_count * 0.9 as a rough capacity limit
                    demand = max(0, min(demand, z_ev_count * 0.9))
                    
                    demand_logs.append(DemandLog(
                        zone_id=zone.id,
                        timestamp=timestamp,
                        demand_value=demand
                    ))

            if day % 10 == 0:
                print(f"   ... generated day {day}/30")

        db.bulk_save_objects(sessions)
        db.bulk_save_objects(demand_logs)
        db.commit()

        print("Retraining XGBoost models for Almaty zones...")
        predictor = DemandPredictor()
        for zone in zones:
            success = predictor.train_model(zone.id)
            print(f"   - Zone {zone.id} ({zone.name}): {'Success' if success else 'Failed'}")

        print("Database successfully seeded and models retrained!")

    except Exception as e:
        print(f"Error seeding database: {e}")
        db.rollback()
        raise e
    finally:
        db.close()

if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    asyncio.run(seed_stations())
