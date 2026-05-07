#!/usr/bin/env python3
"""Quick seeding script for Bengaluru zones only"""

import sys
sys.path.insert(0, 'D:\\gridsense-ai\\backend')

from app.database import SessionLocal, Base, engine
from app.models import Zone, ChargingStation, User
import random

# Create tables
Base.metadata.create_all(bind=engine)

db = SessionLocal()

try:
    # Check if zones already exist
    existing_zones = db.query(Zone).count()
    if existing_zones == 0:
        print("Creating Bengaluru zones...")
        zones_data = [
            {"name": "Indiranagar", "lat_center": 12.97, "lng_center": 77.64},
            {"name": "Whitefield", "lat_center": 12.97, "lng_center": 77.73},
            {"name": "Koramangala", "lat_center": 12.94, "lng_center": 77.63},
            {"name": "HSR Layout", "lat_center": 12.93, "lng_center": 77.62},
            {"name": "Marathahalli", "lat_center": 12.96, "lng_center": 77.74},
        ]
        
        zones = []
        for zone_data in zones_data:
            zone = Zone(**zone_data)
            db.add(zone)
            zones.append(zone)
            print(f"  ✓ Added zone: {zone_data['name']}")
        
        db.commit()
        print(f"✓ Created {len(zones)} zones")
    else:
        print(f"✓ Database already has {existing_zones} zones")
        zones = db.query(Zone).all()
    
    # Add sample stations to each zone
    existing_stations = db.query(ChargingStation).count()
    if existing_stations == 0:
        print("Creating sample charging stations...")
        station_types = [
            {"capacity": 22, "price_per_kwh": 0.35},
            {"capacity": 11, "price_per_kwh": 0.30},
            {"capacity": 7.4, "price_per_kwh": 0.25},
        ]
        
        total_stations = 0
        for zone in zones:
            num_stations = random.randint(5, 10)
            for i in range(num_stations):
                station_type = random.choice(station_types)
                # Add small offset to zone center for station coordinates
                lat_offset = random.uniform(-0.01, 0.01)
                lng_offset = random.uniform(-0.01, 0.01)
                
                station = ChargingStation(
                    zone_id=zone.id,
                    capacity=station_type["capacity"],
                    price_per_kwh=station_type["price_per_kwh"],
                    latitude=zone.lat_center + lat_offset,
                    longitude=zone.lng_center + lng_offset,
                )
                db.add(station)
                total_stations += 1
        
        db.commit()
        print(f"✓ Created {total_stations} sample stations")
    else:
        print(f"✓ Database already has {existing_stations} stations")
    
    print("✓ Database seeding complete!")
    
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
finally:
    db.close()
