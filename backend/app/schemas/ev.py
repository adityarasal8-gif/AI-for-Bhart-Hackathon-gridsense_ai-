from pydantic import BaseModel, ConfigDict
from typing import List, Optional, Dict, Any
from datetime import datetime

class DemandPrediction(BaseModel):
    demand: float
    confidence: float
    factors: List[str]

class OptimizationResult(BaseModel):
    recommended_windows: List[dict]
    reason: str
    confidence: float

class LocationRecommendation(BaseModel):
    station_id: int
    zone_id: int
    zone_name: str
    name: str
    lat: float
    lng: float
    score: float
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    cluster_size: Optional[int] = None
    grid_stress_score: Optional[float] = None
    predicted_demand: Optional[float] = None
    wait_time: Optional[float] = None
    capacity: Optional[float] = None
    status: Optional[str] = None
    operator: Optional[str] = None
    justification: str

class SimulationResult(BaseModel):
    time_series: List[dict]
    total_sessions: int
    peak_demand: float

class RealtimeDemand(BaseModel):
    zone_id: int
    current_demand: float
    trend: str  # "increasing", "decreasing", "stable"
    timestamp: datetime

class ForecastData(BaseModel):
    hour: int
    predicted_demand: float
    confidence_lower: float
    confidence_upper: float
    baseline_demand: float

class DemandForecast(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    zone_id: int
    forecasts: List[ForecastData]
    model_accuracy: float
    baseline_comparison: str

class OptimizationImpact(BaseModel):
    before_peak: float
    after_peak: float
    reduction_percent: float
    zone_id: int
    scenarios: Optional[Dict[str, Any]] = None

class Alert(BaseModel):
    zone_id: int
    alert_type: str  # "high_demand", "overload_risk"
    severity: str  # "low", "medium", "high"
    message: str
    timestamp: datetime

class ROIRecommendation(BaseModel):
    zone_id: int
    zone_name: str
    expected_utilization: float
    estimated_roi: float
    payback_period_months: int
    justification: str

class DashboardSummary(BaseModel):
    total_demand: float
    peak_load: float
    optimized_peak: float
    reduction_percent: float
    high_risk_zones: List[int]
    recommended_zones: List[int]
    realtime_snapshot: List[RealtimeDemand]
    timestamp: datetime

class APIResponse(BaseModel):
    success: bool
    data: Optional[dict] = None
    message: Optional[str] = None
    explanation: Optional[List[str]] = None
