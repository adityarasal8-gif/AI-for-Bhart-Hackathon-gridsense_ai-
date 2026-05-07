from fastapi import APIRouter
from app.services.optimization_bridge import compare_zone
from app.schemas.ev import OptimizationImpact

router = APIRouter()

@router.get("/{zone_id}", response_model=OptimizationImpact)
async def get_optimization_impact(zone_id: int):
    """Get before/after optimization impact for a zone"""
    result = await compare_zone(zone_id)
    return OptimizationImpact(**result)