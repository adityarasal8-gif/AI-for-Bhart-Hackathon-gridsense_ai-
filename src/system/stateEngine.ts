const CONFIGURED_API_URL = import.meta.env.VITE_API_URL ?? '/api';
const LOCAL_BACKEND_URLS = [
  'http://127.0.0.1:8000',
  'http://127.0.0.1:8001',
  'http://localhost:8000',
  'http://localhost:8001',
];
const POLL_MS = 3000;

export type Zone = {
  id: number;
  name: string;
  lat: number;
  lng: number;
  capacity: number;
  current_demand: number;
  status: 'GREEN' | 'YELLOW' | 'RED';
};

export type Station = {
  id: number | string;
  name: string;
  lat: number;
  lng: number;
  load?: number;
  capacity?: number;
  status?: 'GREEN' | 'YELLOW' | 'RED' | string;
  distance?: number;
  wait_time?: number;
  operator?: string;
  source?: string;
  sources?: string[];
  osm_match?: boolean;
  osm_id?: number | string;
  osm_name?: string;
};

export type PredictionPoint = {
  hour: number;
  predicted_demand: number;
  confidence: number;
  timestamp: string;
};

export type PredictionSummary = {
  next_6h_avg: number;
  peak_hour: number | null;
  peak_value: number;
};

export type DemandPredictions = {
  predictions: PredictionPoint[];
  summary: PredictionSummary;
};

export type ZonePredictionPoint = {
  zone_id: number;
  zone_name?: string;
  lat: number;
  lng: number;
  predicted_demand: number;
  confidence: number;
  factors?: string[];
  timestamp?: string;
};

export type PlanningRecommendation = {
  zone_id: number;
  zone_name: string;
  score: number;
  latitude: number;
  longitude: number;
  cluster_size: number;
  justification: string;
};

export type Alert = {
  zone_id: number;
  alert_type: string;
  severity: string;
  message: string;
  timestamp: string;
};

export type SystemState = {
  zones: Zone[];
  stations: Station[];
  predictions: DemandPredictions;
  prediction_points: ZonePredictionPoint[];
  planning_recommendations: PlanningRecommendation[];
  total_demand: number;
  peak_load: number;
  optimized_peak: number;
  reduction_percent: number;
  alerts: Alert[];
  timestamp: string;
  current_hour: number;
  scenario: string | null;
  data_source: 'live-backend' | 'loading';
};

export const createInitialState = (): SystemState => ({
  zones: [],
  stations: [],
  predictions: {
    predictions: [],
    summary: {
      next_6h_avg: 0,
      peak_hour: null,
      peak_value: 0,
    },
  },
  prediction_points: [],
  planning_recommendations: [],
  total_demand: 0,
  peak_load: 0,
  optimized_peak: 0,
  reduction_percent: 0,
  alerts: [],
  timestamp: new Date().toISOString(),
  current_hour: new Date().getHours(),
  scenario: null,
  data_source: 'loading'
});

const EMPTY_STATE = createInitialState();

let cachedState: SystemState = EMPTY_STATE;
let started = false;
let backendPollTimer: ReturnType<typeof setInterval> | null = null;
const listeners: ((state: SystemState) => void)[] = [];

function toIsoString(value: any): string {
  if (!value) return new Date().toISOString();
  if (typeof value === 'string') return value;
  if (typeof value?.toDate === 'function') return value.toDate().toISOString();
  if (typeof value?.seconds === 'number') return new Date(value.seconds * 1000).toISOString();
  return new Date().toISOString();
}

function normalizeBackendState(raw: any): SystemState {
  const payload = raw?.data ?? raw;
  const predictionsPayload = payload?.predictions ?? {};
  const summaryPayload = predictionsPayload?.summary ?? {};
  const peakHourRaw = summaryPayload?.peak_hour;
  const peakHourValue = peakHourRaw === null || peakHourRaw === undefined ? null : Number(peakHourRaw);
  const peakHour = Number.isFinite(peakHourValue) ? peakHourValue : null;
  return {
    zones: Array.isArray(payload?.zones) ? payload.zones : [],
    stations: Array.isArray(payload?.stations) ? payload.stations : [],
    predictions: {
      predictions: Array.isArray(predictionsPayload?.predictions) ? predictionsPayload.predictions : [],
      summary: {
        next_6h_avg: Number(summaryPayload?.next_6h_avg ?? 0),
        peak_hour: peakHour,
        peak_value: Number(summaryPayload?.peak_value ?? 0),
      },
    },
    prediction_points: Array.isArray(payload?.prediction_points) ? payload.prediction_points : [],
    planning_recommendations: Array.isArray(payload?.planning_recommendations) ? payload.planning_recommendations : [],
    total_demand: Number(payload?.total_demand ?? 0),
    peak_load: Number(payload?.peak_load ?? 0),
    optimized_peak: Number(payload?.optimized_peak ?? 0),
    reduction_percent: Number(payload?.reduction_percent ?? 0),
    alerts: Array.isArray(payload?.alerts) ? payload.alerts : [],
    timestamp: toIsoString(payload?.timestamp),
    current_hour: Number(payload?.current_hour ?? new Date().getHours()),
    scenario: payload?.scenario ?? null,
    data_source: 'live-backend'
  };
}

function getApiCandidates(): string[] {
  const configured = CONFIGURED_API_URL.replace(/\/$/, '');
  const candidates = [configured, ...LOCAL_BACKEND_URLS];

  if (configured.startsWith('http')) {
    return Array.from(new Set(candidates));
  }

  return Array.from(new Set(candidates));
}

async function fetchBackendState(): Promise<SystemState | null> {
  const candidates = getApiCandidates();

  for (const baseUrl of candidates) {
    try {
      const response = await fetch(`${baseUrl}/ev/state`, {
        signal: AbortSignal.timeout(5000),
      });
      if (!response.ok) continue;
      const raw = await response.json();
      const normalized = normalizeBackendState(raw);
      return normalized;
    } catch {
      continue;
    }
  }

  return null;
}

function stopBackendPolling() {
  if (backendPollTimer) {
    clearInterval(backendPollTimer);
    backendPollTimer = null;
  }
}

function startBackendPolling() {
  if (backendPollTimer) return;

  const pull = async () => {
    const state = await fetchBackendState();
    if (!state) return;
    cachedState = state;
    emitState();
  };

  pull();
  backendPollTimer = setInterval(pull, POLL_MS);
}

function emitState() {
  for (const listener of listeners) {
    listener(cachedState);
  }
}

export function getCachedState(): SystemState {
  return cachedState;
}

export function subscribeSystemState(listener: (state: SystemState) => void): () => void {
  listeners.push(listener);
  listener(cachedState);

  return () => {
    const idx = listeners.indexOf(listener);
    if (idx >= 0) listeners.splice(idx, 1);
  };
}

export function startSystemEngine() {
  if (started) return;
  started = true;
  startBackendPolling();
}

export function stopSystemEngine() {
  stopBackendPolling();
  started = false;
}
