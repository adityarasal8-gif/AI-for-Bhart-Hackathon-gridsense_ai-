#!/usr/bin/env python3
import sys
sys.path.insert(0, 'D:\\gridsense-ai\\backend')

from app.database import SessionLocal, engine, Base
from app.models.zone import Zone
from app.models.charging_station import ChargingStation
import asyncio

async def test_live_data():
    print("=== Testing live_data function ===")
    from app.services.live_data import build_live_system_state
    
    # First ensure tables exist
    Base.metadata.create_all(bind=engine)
    print("Tables created/verified")
    
    # Test direct query
    db = SessionLocal()
    zones = db.query(Zone).all()
    print(f"Direct query: {len(zones)} zones")
    db.close()
    
    # Test live_data function
    state = await build_live_system_state()
    print(f"Live state zones: {len(state['zones'])}")
    print(f"Data source: {state['data_source']}")
    
    if state['zones']:
        print(f"First zone: {state['zones'][0]}")

asyncio.run(test_live_data())
