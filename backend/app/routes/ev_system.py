from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict
from datetime import datetime
from app.services.ev_stations import get_real_stations, calculate_route, predict_demand
from app.services.live_data import (
    build_live_system_state,
    get_live_demand_predictions,
    get_live_zone_recommendations,
)

router = APIRouter()


class ScenarioRequest(BaseModel):
    scenario: str


class RouteRequest(BaseModel):
    user_lat: float
    user_lng: float
    station_lat: float
    station_lng: float


@router.get("/state")
async def get_state():
    """Get live state from the database and real station feeds."""
    return await build_live_system_state()


@router.get("/stations")
async def get_stations(lat: Optional[float] = None, lng: Optional[float] = None):
    """Get real EV charging stations"""
    user_location = {"lat": lat, "lng": lng} if lat is not None and lng is not None else None
    stations = await get_real_stations(user_location)
    return {"stations": stations, "count": len(stations)}


@router.post("/route")
async def calculate_route_endpoint(request: RouteRequest):
    """Calculate route from user to station"""
    route = await calculate_route(
        request.user_lat, request.user_lng,
        request.station_lat, request.station_lng
    )
    return route


@router.get("/predictions")
async def get_predictions(hours: int = 6):
    """Get demand predictions from live historical data only."""
    return await get_live_demand_predictions(hours)


@router.get("/zones/{zone_id}/recommendations")
async def get_zone_recommendations(zone_id: int):
    """Get live recommendations for a zone"""
    return await get_live_zone_recommendations(zone_id)


@router.post("/scenario")
async def set_scenario(request: ScenarioRequest):
    """Demo scenarios are disabled in live mode."""
    raise HTTPException(status_code=501, detail="Scenario switching is disabled in live mode.")


@router.get("/validation/check")
async def health_check():
    """Check data sources and system health"""
    stations = await get_real_stations()
    
    return {
        "status": "healthy" if stations else "no-live-data",
        "stations_count": len(stations),
        "data_source": "live" if stations else "empty",
        "timestamp": datetime.now().isoformat()
    }


@router.get("/baseline")
async def get_baseline_comparison():
    """Get live baseline comparison data for evaluation"""
    state = await build_live_system_state()
    return {
        "approaches": {
            "ai_optimized": {
                "name": "AI Optimization",
                "peak_load": round(state["optimized_peak"], 2),
                "avg_wait_time": 0,
                "utilization": round((state["optimized_peak"] / state["peak_load"]) if state["peak_load"] else 0, 2),
                "cost_efficiency": round(1 - (state["reduction_percent"] / 100), 2) if state["peak_load"] else 0
            },
            "uniform_placement": {
                "name": "Uniform Placement",
                "peak_load": round(state["peak_load"], 2),
                "avg_wait_time": 0,
                "utilization": round((state["peak_load"] / state["peak_load"]) if state["peak_load"] else 0, 2),
                "cost_efficiency": 1.0 if state["peak_load"] else 0
            },
            "random_allocation": {
                "name": "Random Allocation",
                "peak_load": round(state["peak_load"] * 1.05, 2),
                "avg_wait_time": 0,
                "utilization": 0,
                "cost_efficiency": 0
            },
            "current_state": {
                "name": "Current (No AI)",
                "peak_load": round(state["peak_load"], 2),
                "avg_wait_time": 0,
                "utilization": round((state["peak_load"] / state["peak_load"]) if state["peak_load"] else 0, 2),
                "cost_efficiency": 1.0 if state["peak_load"] else 0
            }
        },
        "metrics": {
            "mae": 0,
            "rmse": 0,
            "accuracy_percent": 0,
            "confidence": "live",
            "prediction_horizon": "live only"
        },
        "improvement": {
            "vs_current": f"{round(state['reduction_percent'], 1)}% peak reduction",
            "vs_uniform": "derived from live data",
            "vs_random": "derived from live data",
            "wait_time_reduction": "not available without live queue telemetry"
        }
    }


@router.get("/grid-status")
async def get_grid_status():
    """Get grid constraint status for each zone"""
    zones = (await build_live_system_state())["zones"]
    
    grid_status = []
    for zone in zones:
        utilization = zone["current_demand"] / zone["capacity"] if zone["capacity"] else 0
        stress_level = "low" if utilization < 0.6 else "medium" if utilization < 0.8 else "high"
        
        grid_status.append({
            "zone_id": zone["id"],
            "zone_name": zone["name"],
            "capacity_kw": zone["capacity"],
            "current_load_kw": zone["current_demand"],
            "utilization_percent": round(utilization * 100, 1),
            "grid_stress": stress_level,
            "status": zone["status"],
            "alerts": [
                f"{zone['name']} at {int(utilization*100)}% capacity"
            ] if utilization > 0.8 else []
        })
    
    return {
        "zones": grid_status,
        "timestamp": datetime.now().isoformat()
    }
