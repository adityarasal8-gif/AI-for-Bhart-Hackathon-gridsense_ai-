from fastapi import APIRouter, HTTPException
from app.schemas.ev import RealtimeDemand
from datetime import datetime
from app.database import SessionLocal
from app.models import DemandLog, Zone
from typing import List

router = APIRouter()

@router.post("/start_simulation")
async def start_realtime_simulation():
    """Simulation is disabled in live mode."""
    raise HTTPException(status_code=501, detail="Simulation is disabled in live mode.")


@router.get("/demand", response_model=List[RealtimeDemand])
async def get_all_realtime_demand():
    """Get live demand snapshot for all zones"""
    db = SessionLocal()
    try:
        zones = db.query(Zone).all()
        latest_logs = (
            db.query(DemandLog)
            .order_by(DemandLog.timestamp.desc())
            .all()
        )
    finally:
        db.expunge_all()
        db.close()

    latest_by_zone = {}
    for log in latest_logs:
        if log.zone_id not in latest_by_zone:
            latest_by_zone[log.zone_id] = log

    results = []
    for zone in zones:
        log = latest_by_zone.get(zone.id)
        results.append({
            "zone_id": zone.id,
            "current_demand": float(log.demand_value) if log else 0.0,
            "trend": "stable",
            "timestamp": log.timestamp if log else datetime.now(),
        })

    return results


@router.get("/{zone_id}", response_model=RealtimeDemand)
async def get_realtime_demand(zone_id: int):
    """Get the latest stored demand for a zone."""
    db = SessionLocal()
    try:
        log = (
            db.query(DemandLog)
            .filter(DemandLog.zone_id == zone_id)
            .order_by(DemandLog.timestamp.desc())
            .first()
        )
        if not log:
            return RealtimeDemand(zone_id=zone_id, current_demand=0.0, trend="stable", timestamp=datetime.now())
        return RealtimeDemand(zone_id=zone_id, current_demand=float(log.demand_value), trend="stable", timestamp=log.timestamp)
    finally:
        db.expunge_all()
        db.close()