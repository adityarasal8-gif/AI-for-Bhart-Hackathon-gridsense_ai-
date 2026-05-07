#!/usr/bin/env python3
import sys
sys.path.insert(0, 'D:\\gridsense-ai\\backend')

from app.database import SessionLocal
from app.models.zone import Zone

print("Testing database query from app...")
db = SessionLocal()
zones = db.query(Zone).all()
print(f"Zone query result: {len(zones)} zones")
for zone in zones:
    print(f"  - {zone.id}: {zone.name}")
db.close()
