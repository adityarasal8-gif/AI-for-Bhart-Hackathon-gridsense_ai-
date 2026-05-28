#!/usr/bin/env python3
"""Seed script to wipe old zones and populate Almaty zones."""

import asyncio
import sys

sys.path.insert(0, 'D:\\gridsense-ai\\backend')

from app.database import SessionLocal, Base, engine
from app.models import Zone, ChargingStation, ChargingSession
from app.services.zone_catalog import ZONE_CATALOG
from app.services.station_inventory import refresh_osm_station_inventory


async def main():
    print("Setting up Almaty Zones in Database...")
    
    # Ensure tables exist
    Base.metadata.create_all(bind=engine)
    
    db = SessionLocal()
    try:
        # Delete old data
        print("Clearing old charging sessions...")
        db.query(ChargingSession).delete(synchronize_session=False)
        print("Clearing old charging stations...")
        db.query(ChargingStation).delete(synchronize_session=False)
        print("Clearing old zones...")
        db.query(Zone).delete(synchronize_session=False)
        db.commit()
        
        # Insert new Almaty zones
        zones = []
        for zone_data in ZONE_CATALOG:
            zone = Zone(
                id=zone_data["id"],
                name=zone_data["name"],
                lat_center=zone_data["lat"],
                lng_center=zone_data["lng"]
            )
            db.add(zone)
            zones.append(zone)
            print(f"  + Added zone: {zone_data['name']}")
            
        db.commit()
        print(f"Done. Created {len(zones)} Almaty zones.")
        
    except Exception as e:
        print(f"Error during zone seeding: {e}")
        db.rollback()
    finally:
        db.close()
        
    print("Fetching actual OSM stations for Almaty and populating database...")
    try:
        inserted = await refresh_osm_station_inventory(force=True)
        print(f"Successfully fetched and stored {inserted} charging stations from OSM!")
    except Exception as e:
        print(f"Error during OSM station fetch: {e}")

if __name__ == "__main__":
    asyncio.run(main())
