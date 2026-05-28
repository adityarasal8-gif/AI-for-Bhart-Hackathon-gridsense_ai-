import type {
  Alert,
  Baselines,
  DashboardData,
  DemandPrediction,
  FailureScenario,
  Forecast,
  ModelMetrics,
  NearbyStation,
  OptimizationImpact,
  OptimizationResult,
  RealisticImpact,
  RealtimeSnapshot,
  Recommendation,
  RobustnessPoint,
  ROI,
  SensitivityPoint,
  SimulationResult,
} from './api';

const NOW = new Date().toISOString();

export const mockRealtime: RealtimeSnapshot[] = [
  { zone_id: 1, current_demand: 450.5, trend: 'increasing', timestamp: NOW },
  { zone_id: 2, current_demand: 520.1, trend: 'stable', timestamp: NOW },
  { zone_id: 3, current_demand: 680.2, trend: 'increasing', timestamp: NOW },
  { zone_id: 4, current_demand: 380.0, trend: 'stable', timestamp: NOW },
  { zone_id: 5, current_demand: 420.0, trend: 'stable', timestamp: NOW },
  { zone_id: 6, current_demand: 470.0, trend: 'stable', timestamp: NOW },
  { zone_id: 7, current_demand: 610.0, trend: 'increasing', timestamp: NOW },
  { zone_id: 8, current_demand: 310.0, trend: 'stable', timestamp: NOW },
  { zone_id: 9, current_demand: 390.0, trend: 'stable', timestamp: NOW },
  { zone_id: 10, current_demand: 560.0, trend: 'increasing', timestamp: NOW },
  { zone_id: 11, current_demand: 340.0, trend: 'stable', timestamp: NOW },
  { zone_id: 12, current_demand: 520.0, trend: 'stable', timestamp: NOW },
];

export const mockDashboardData: DashboardData = {
  total_demand: 5630.8,
  peak_load: 680.2,
  optimized_peak: 4410.0,
  reduction_percent: 21.7,
  high_risk_zones: [3],
  recommended_zones: [4],
  realtime_snapshot: mockRealtime,
  timestamp: NOW,
};

export const mockAlerts: Alert[] = [
  {
    zone_id: 3,
    alert_type: 'Overload Warning',
    severity: 'high',
    message: 'Zone 3 approaching maximum capacity. Optimization recommended.',
    timestamp: NOW,
  },
  {
    zone_id: 1,
    alert_type: 'Demand Surge',
    severity: 'medium',
    message: 'Rapid demand increase detected in Zone 1.',
    timestamp: NOW,
  },
];

export const mockROI: ROI[] = [
  {
    zone_id: 4,
    zone_name: 'Tech Park South',
    expected_utilization: 85,
    estimated_roi: 24.5,
    payback_period_months: 18,
    justification: 'High density of new commercial developments and lack of existing infrastructure.',
  },
  {
    zone_id: 5,
    zone_name: 'Highway 99 Junction',
    expected_utilization: 60,
    estimated_roi: 15.2,
    payback_period_months: 24,
    justification: 'Strategic transit corridor with increasing EV traffic.',
  },
];

export const mockRecommendations: Recommendation[] = [
  {
    zone_id: 4,
    zone_name: 'Tech Park South',
    score: 92,
    justification: 'Optimal balance of high expected demand and low installation costs.',
    type: 'station',
    headline: 'Add chargers in Tech Park South',
    why: 'Highest expected utilization with moderate installation cost',
    benefits: ['85% expected utilization', '18-month payback', 'Network coverage expansion'],
    confidence: '92%',
  },
  {
    zone_id: 5,
    zone_name: 'Highway 99 Junction',
    score: 78,
    justification: 'Crucial for network coverage, moderate ROI expected.',
    type: 'station',
    headline: 'Add chargers at Highway 99 Junction',
    why: 'Strategic location for network coverage',
    benefits: ['Critical coverage gap', 'Moderate ROI', 'Highway corridor support'],
    confidence: '78%',
  },
];

export const mockSimulation: SimulationResult = {
  time_series: Array.from({ length: 24 }).map((_, i) => ({
    hour: i,
    demand: 300 + Math.sin((i / 24) * Math.PI) * 500 + ((i * 17) % 80),
    active_sessions: Math.floor(20 + Math.sin((i / 24) * Math.PI) * 50 + (i % 7)),
  })),
  total_sessions: 1250,
  peak_demand: 890.2,
};

export const mockNearbyStations: NearbyStation[] = [
  {
    id: 1,
    name: 'Almaty Energy Medeu Plaza',
    lat: 43.1686,
    lng: 77.0599,
    current_load: 86,
    capacity: 160,
    status: 'GREEN',
    recommendation_flag: true,
    distance_km: 1.2,
    queue_time: 0,
    predicted_peak_time: '20:00',
    recommendation: 'Best immediate option: low load and no queue.',
    is_best_option: true,
  },
  {
    id: 2,
    name: 'Almaty Energy Almaly Central',
    lat: 43.2567,
    lng: 76.9285,
    current_load: 140,
    capacity: 180,
    status: 'YELLOW',
    recommendation_flag: false,
    distance_km: 2.1,
    queue_time: 8,
    predicted_peak_time: '19:30',
  },
  {
    id: 3,
    name: 'Almaty Energy Bostandyk Tech Hub',
    lat: 43.2087,
    lng: 76.833,
    current_load: 168,
    capacity: 180,
    status: 'RED',
    recommendation_flag: false,
    distance_km: 3.5,
    queue_time: 18,
    predicted_peak_time: '18:45',
  },
  {
    id: 4,
    name: 'Almaty Energy Auezov Phase 1',
    lat: 43.2235,
    lng: 76.8684,
    current_load: 92,
    capacity: 150,
    status: 'GREEN',
    recommendation_flag: true,
    distance_km: 5.2,
    queue_time: 0,
    predicted_peak_time: '20:15',
    recommendation: 'Good fallback for south Almaty commuters.',
    is_best_option: false,
  },
  {
    id: 5,
    name: 'Almaty Energy Samal 4th Block',
    lat: 43.234,
    lng: 76.9555,
    current_load: 105,
    capacity: 160,
    status: 'GREEN',
    recommendation_flag: true,
    distance_km: 2.8,
    queue_time: 0,
    predicted_peak_time: '19:45',
    recommendation: 'Low wait station close to residential demand.',
    is_best_option: false,
  },
  {
    id: 6,
    name: 'Almaty Energy Abay Metro',
    lat: 43.237,
    lng: 76.945,
    current_load: 124,
    capacity: 160,
    status: 'YELLOW',
    recommendation_flag: false,
    distance_km: 1.5,
    queue_time: 5,
    predicted_peak_time: '18:30',
  },
  {
    id: 7,
    name: 'Almaty Energy Turksib Gate 5',
    lat: 43.3171,
    lng: 76.95,
    current_load: 72,
    capacity: 140,
    status: 'GREEN',
    recommendation_flag: true,
    distance_km: 6.1,
    queue_time: 0,
    predicted_peak_time: '19:00',
    recommendation: 'Best north Almaty option with spare capacity.',
    is_best_option: false,
  },
  {
    id: 8,
    name: 'Almaty Energy Airport Corridor',
    lat: 43.3512,
    lng: 77.0327,
    current_load: 96,
    capacity: 180,
    status: 'GREEN',
    recommendation_flag: true,
    distance_km: 23.6,
    queue_time: 0,
    predicted_peak_time: '21:00',
    recommendation: 'Useful for airport corridor trips and fleet staging.',
    is_best_option: false,
  },
];

export const getMockDemandPrediction = (zoneId: number): DemandPrediction => ({
  demand: zoneId === 3 ? 950.0 : 390.0 + zoneId * 22,
  confidence: Math.min(0.94, 0.84 + zoneId * 0.008),
  factors: ['Weather: Clear', 'Time: Peak Commute', 'Local Event: None'],
});

export const getMockForecast = (zoneId: number): Forecast => ({
  zone_id: zoneId,
  zone_name: `Zone ${zoneId}`,
  model: 'XGBoost',
  forecasts: Array.from({ length: 24 }).map((_, i) => {
    const base = 200 + Math.sin((i / 24) * Math.PI) * 400;
    return {
      hour: i,
      label: `${i.toString().padStart(2, '0')}:00`,
      predicted_demand: base + ((i * 19) % 45),
      confidence_lower: base - 50,
      confidence_upper: base + 100,
      confidence_tier: 'High' as const,
      baseline_demand: base,
      status: 'STABLE' as const,
      timestamp: new Date().toISOString(),
      explanation: { reason: 'Normal operation', impact: 'Within limits', confidence: '92% confidence' },
    };
  }),
  peak: { hour: 18, label: '18:00', predicted_demand: 620, confidence_upper: 720 },
  model_accuracy: 0.92,
  baseline_comparison: 'Predicted demand is 5% higher than baseline historical average.',
});

export const getMockOptimization = (zoneId: number): OptimizationResult => ({
  recommended_windows: [
    {
      hour: 10,
      power: 45.0,
      percentage: 80,
    },
    {
      hour: 11,
      power: 50.0,
      percentage: 100,
    },
  ],
  reason: `Shifted 150kWh from peak hours to off-peak for Zone ${zoneId}.`,
  confidence: 0.88,
  reduction_percent: 15.7,
  before_peak: 890.2,
  after_peak: 750.0,
});

export const getMockImpact = (zoneId: number): OptimizationImpact => ({
  before_peak: 890.2,
  after_peak: 750.0,
  reduction_percent: 15.7,
  zone_id: zoneId,
});

export const getMockRealisticImpact = (zoneId: number, adoptionRate = 0.6): RealisticImpact => ({
  zone_id: zoneId,
  ideal_peak_reduction: '22.4%',
  user_adoption_rate: `${Math.round(adoptionRate * 100)}%`,
  realistic_peak_reduction: `${(22.4 * adoptionRate).toFixed(1)}%`,
  explanation: {
    demand_weight: 0.74,
    time_factor: 0.81,
    spillover: 0.12,
  },
});

export const mockBaselines: Baselines = {
  no_optimization: { peak_load: 890, utilization: '96%', cost_efficiency: 'Low' },
  random_allocation: { peak_load: 810, utilization: '88%', cost_efficiency: 'Medium' },
  rule_based_night: { peak_load: 760, utilization: '82%', cost_efficiency: 'Medium' },
  uniform_placement: { peak_load: 795, utilization: '86%', cost_efficiency: 'Medium' },
  ai_optimized: { peak_load: 680, utilization: '73%', cost_efficiency: 'High', improvement: '23.6% lower peak load' },
};

export const mockModelMetrics: ModelMetrics = {
  mae: 42.3,
  rmse: 58.7,
  mape: 8.9,
  data_points: 17520,
  validation_note: 'Validated with synthetic Almaty feeder profiles and EV session patterns.',
};

export const mockSensitivity: SensitivityPoint[] = [
  { uncertainty: 'Low', adoption: '40%', peak_reduction: 10.4 },
  { uncertainty: 'Medium', adoption: '60%', peak_reduction: 15.7 },
  { uncertainty: 'High', adoption: '80%', peak_reduction: 20.1 },
];

export const mockRobustness: RobustnessPoint[] = [
  { missing_data: '0%', accuracy: 92 },
  { missing_data: '10%', accuracy: 89 },
  { missing_data: '25%', accuracy: 84 },
];

export const mockFailureScenario: FailureScenario = {
  scenario_type: 'Almaty feeder overload',
  impact: 'Predicted 18-minute local queue and 94% transformer utilization.',
  ai_response: [
    'Divert 32% of flexible sessions to Medeu and Samal.',
    'Move non-urgent charging from 7 PM to 11 PM.',
    'Reserve emergency capacity for buses and fleet depots.',
  ],
  grid_stability_recovered_in: '11 minutes',
};
