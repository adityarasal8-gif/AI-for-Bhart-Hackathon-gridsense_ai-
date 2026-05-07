from fastapi import APIRouter, HTTPException, UploadFile, File
from typing import Dict, List

from app.services.live_data import build_live_system_state
from app.services.optimization_bridge import compare_zone

router = APIRouter()

@router.post("/data/upload")
async def upload_real_data(file: UploadFile = File(...)):
    """Dataset uploads are not supported in live mode."""
    raise HTTPException(status_code=501, detail="Dataset uploads are not supported in live mode.")

@router.get("/data/status")
async def get_data_status():
    """Check whether live data is available."""
    state = await build_live_system_state()
    return {"is_real_data": state.get("data_source") == "live", "data_source": state.get("data_source")}

@router.get("/impact/realistic")
async def get_realistic_impact(zone_id: int = 1, adoption_rate: float = 0.60):
    """Calculate impact from the live optimizer and an adoption rate."""
    comparison = await compare_zone(zone_id)
    base_reduction = float(comparison["reduction_percent"])
    realistic_reduction = round(base_reduction * adoption_rate, 2)
    
    return {
        "zone_id": zone_id,
        "ideal_peak_reduction": f"{base_reduction}%",
        "user_adoption_rate": f"{int(adoption_rate * 100)}%",
        "realistic_peak_reduction": f"{realistic_reduction}%",
        "explanation": {
            "demand_weight": 0.6,
            "time_factor": 0.3,
            "spillover": 0.1
        }
    }

@router.get("/locations/advanced")
async def get_advanced_locations():
    """Advanced infrastructure planning based on live zone utilization."""
    state = await build_live_system_state()
    zones = []
    for zone in state.get("zones", []):
        capacity = zone.get("capacity") or 0
        current = zone.get("current_demand") or 0
        utilization = (current / capacity) if capacity else 0
        score = round((utilization * 0.7) + ((1 - utilization) * 0.3), 2)
        zones.append({
            "id": zone["id"],
            "name": zone["name"],
            "demand_growth": round(utilization, 2),
            "distance_gap": 0,
            "capacity_margin": round(max(0, 1 - utilization), 2),
            "final_score": score,
            "justification": "Derived from live utilization and capacity only.",
        })

    return sorted(zones, key=lambda x: x["final_score"], reverse=True)

@router.get("/scenario/failure")
async def get_failure_scenario():
    """Scenario simulations are disabled in live mode."""
    raise HTTPException(status_code=501, detail="Scenario simulations are disabled in live mode.")

@router.get("/baselines/compare")
async def compare_baselines():
    """Comparison baselines derived from live state only."""
    state = await build_live_system_state()
    return {
        "no_optimization": {"peak_load": state["peak_load"], "utilization": "live", "cost_efficiency": "live", "improvement": "0%"},
        "random_allocation": {"peak_load": state["peak_load"], "utilization": "live", "cost_efficiency": "live", "improvement": "0%"},
        "rule_based_night": {"peak_load": state["optimized_peak"], "utilization": "live", "cost_efficiency": "live", "improvement": f"{round(state['reduction_percent'], 1)}%"},
        "ai_optimized": {"peak_load": state["optimized_peak"], "utilization": "live", "cost_efficiency": "live", "improvement": f"{round(state['reduction_percent'], 1)}%"}
    }

@router.get("/model/metrics")
async def get_model_metrics():
    """Model metrics are unavailable until a live evaluation dataset exists."""
    raise HTTPException(status_code=501, detail="Model metrics require a live evaluation dataset.")

@router.get("/analysis/sensitivity")
async def get_sensitivity_analysis():
    """Sensitivity analysis is unavailable until based on live evaluation data."""
    raise HTTPException(status_code=501, detail="Sensitivity analysis requires live evaluation data.")

@router.get("/analysis/robustness")
async def get_robustness():
    """Robustness analysis is unavailable until based on live evaluation data."""
    raise HTTPException(status_code=501, detail="Robustness analysis requires live evaluation data.")
