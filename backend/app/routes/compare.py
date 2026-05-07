from fastapi import APIRouter
from app.schemas.ev import OptimizationImpact
from app.services.optimization_bridge import compare_zone

router = APIRouter()

@router.get("/{zone_id}", response_model=OptimizationImpact)
async def get_zone_comparison(zone_id: int):
    """Compare optimized charging against unmanaged and uniform baselines."""
    result = await compare_zone(zone_id)
    return OptimizationImpact(**result)
