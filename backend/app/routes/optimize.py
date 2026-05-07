from fastapi import APIRouter
from app.services.optimization_bridge import optimize_zone
from app.schemas.ev import OptimizationResult

router = APIRouter()

@router.get("/{zone_id}", response_model=OptimizationResult)
async def get_optimization(zone_id: int):
    """Get optimized charging schedule for a zone"""
    result = await optimize_zone(zone_id)
    return OptimizationResult(**result)