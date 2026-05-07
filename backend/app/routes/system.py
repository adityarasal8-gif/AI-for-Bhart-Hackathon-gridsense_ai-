from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict
from datetime import datetime
from app.services.live_data import (
    build_live_system_state,
    get_live_demand_predictions,
    get_live_zone_recommendations,
)

router = APIRouter()


class ScenarioRequest(BaseModel):
    scenario: str


@router.get("/state")
async def get_state():
    """Get complete live system state from the database and real station feeds."""
    return await build_live_system_state()


@router.get("/zones/{zone_id}/predictions")
async def get_zone_predictions_endpoint(zone_id: int, hours: int = 24):
    """Get live predictions for a specific zone."""
    predictions = await get_live_demand_predictions(hours)
    return predictions


@router.get("/zones/{zone_id}/forecast")
async def get_multi_day_forecast_endpoint(zone_id: int):
    """Multi-day forecasts are disabled until they can be sourced from live data."""
    raise HTTPException(status_code=501, detail="Multi-day forecasts require live historical data.")


@router.get("/zones/{zone_id}/recommendations")
async def get_zone_recommendations_endpoint(zone_id: int):
    """Get live recommendations for a zone."""
    return await get_live_zone_recommendations(zone_id)


@router.post("/scenario")
async def set_scenario_endpoint(request: ScenarioRequest):
    """Scenario switching is disabled in live mode."""
    raise HTTPException(status_code=501, detail="Scenario switching is disabled in live mode.")


@router.get("/validation/raw")
async def get_raw_data():
    """Debug endpoint to show live raw state."""
    state = await build_live_system_state()
    return {
        "zones": [
            {
                "id": z["id"],
                "name": z["name"],
                "current_demand": z["current_demand"],
                "capacity": z.get("capacity"),
                "status": z.get("status")
            }
            for z in state["zones"]
        ],
        "stations": state.get("stations", []),
        "metadata": {
            "current_hour": state["current_hour"],
            "timestamp": state["timestamp"],
            "scenario": state.get("scenario"),
            "data_source": state.get("data_source")
        }
    }


@router.get("/validation/health")
async def health_check():
    """Check whether live data is available."""
    state = await build_live_system_state()
    return {
        "status": "healthy" if state.get("data_source") == "live" else "no-live-data",
        "zones": len(state.get("zones", [])),
        "stations": len(state.get("stations", [])),
        "timestamp": state["timestamp"],
        "data_source": state.get("data_source"),
    }