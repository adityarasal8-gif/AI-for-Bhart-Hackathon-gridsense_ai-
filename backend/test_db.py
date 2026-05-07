#!/usr/bin/env python3
import sys
sys.path.insert(0, 'D:\\gridsense-ai\\backend')
from app.database import SessionLocal
from app.models.zone import Zone
from app.models.charging_station import ChargingStation

db = SessionLocal()
zones = db.query(Zone).all()
print(f"Total zones: {len(zones)}")
for zone in zones:
    print(f"  - {zone.id}: {zone.name} ({zone.lat_center}, {zone.lng_center})")

stations = db.query(ChargingStation).all()
print(f"\nTotal stations: {len(stations)}")
db.close()
