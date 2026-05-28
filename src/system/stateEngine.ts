// Central State Engine
// Operators: polls /ev/state every 3s (grid-wide intelligence)
// EV Owners:  polls /stations/nearby every 10s (battery-friendly)
const API_URL = import.meta.env.VITE_API_URL ?? '/api';

export type UserRole = 'operator' | 'user';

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
  data_source: 'real' | 'fallback' | 'live-backend' | 'loading';
};

// ─── Fallback stations (named real Almaty locations) ────────────────────────
const fallbackStations: Station[] = [
  { id: 1,  name: 'Almaty Charge Hub Medeu',      lat: 43.1686, lng: 77.0599, load: 86,  capacity: 160, status: 'GREEN',  distance: 1.2, wait_time: 0,  operator: 'Almaty Energy', source: 'fallback' },
  { id: 2,  name: 'Almaty Charge Hub Almaly',     lat: 43.2567, lng: 76.9285, load: 140, capacity: 180, status: 'YELLOW', distance: 2.1, wait_time: 8,  operator: 'Almaty Energy', source: 'fallback' },
  { id: 3,  name: 'Almaty Charge Hub Bostandyk',  lat: 43.2087, lng: 76.8330, load: 168, capacity: 180, status: 'RED',    distance: 3.5, wait_time: 18, operator: 'Almaty Energy', source: 'fallback' },
  { id: 4,  name: 'Almaty Charge Hub Auezov',     lat: 43.2235, lng: 76.8684, load: 92,  capacity: 150, status: 'GREEN',  distance: 5.2, wait_time: 0,  operator: 'Almaty Energy', source: 'fallback' },
  { id: 5,  name: 'Almaty Charge Hub Nauryzbay',  lat: 43.3008, lng: 76.8440, load: 105, capacity: 160, status: 'GREEN',  distance: 2.8, wait_time: 0,  operator: 'Almaty Energy', source: 'fallback' },
  { id: 6,  name: 'Almaty Charge Hub Samal',      lat: 43.2340, lng: 76.9555, load: 124, capacity: 160, status: 'YELLOW', distance: 1.5, wait_time: 5,  operator: 'Almaty Energy', source: 'fallback' },
  { id: 7,  name: 'Almaty Charge Hub Turksib',    lat: 43.3171, lng: 76.9500, load: 172, capacity: 200, status: 'YELLOW', distance: 3.2, wait_time: 10, operator: 'Almaty Energy', source: 'fallback' },
  { id: 8,  name: 'Almaty Charge Hub Zhetysu',    lat: 43.3382, lng: 76.9368, load: 72,  capacity: 140, status: 'GREEN',  distance: 6.1, wait_time: 0,  operator: 'Almaty Energy', source: 'fallback' },
  { id: 9,  name: 'Almaty Charge Hub Alatau',     lat: 43.3722, lng: 76.8469, load: 58,  capacity: 120, status: 'GREEN',  distance: 9.4, wait_time: 0,  operator: 'Almaty Energy', source: 'fallback' },
  { id: 10, name: 'Almaty Charge Hub Koktem',     lat: 43.2337, lng: 76.9051, load: 116, capacity: 150, status: 'YELLOW', distance: 4.4, wait_time: 6,  operator: 'Almaty Energy', source: 'fallback' },
  { id: 11, name: 'Almaty Charge Hub Esentai',    lat: 43.2192, lng: 76.8900, load: 132, capacity: 170, status: 'YELLOW', distance: 5.5, wait_time: 7,  operator: 'Almaty Energy', source: 'fallback' },
  { id: 12, name: 'Almaty Charge Hub Airport',    lat: 43.3512, lng: 77.0327, load: 64,  capacity: 130, status: 'GREEN',  distance: 5.0, wait_time: 0,  operator: 'Almaty Energy', source: 'fallback' },
  { id: 13, name: 'Almaty Charge Hub Orbita',     lat: 43.2411, lng: 76.8953, load: 186, capacity: 220, status: 'YELLOW', distance: 4.8, wait_time: 11, operator: 'Almaty Energy', source: 'fallback' },
  { id: 14, name: 'Almaty Charge Hub Medeu East', lat: 43.1802, lng: 77.0713, load: 96,  capacity: 180, status: 'GREEN',  distance: 23.6,wait_time: 0,  operator: 'Almaty Energy', source: 'fallback' },
  { id: 15, name: 'Almaty Charge Hub Koksay',     lat: 43.2795, lng: 76.9724, load: 151, capacity: 170, status: 'RED',    distance: 7.3, wait_time: 15, operator: 'Almaty Energy', source: 'fallback' },
];

const fallbackState: SystemState = {
  zones: [
    { id: 1,  name: 'Medeu',              lat: 43.1686, lng: 77.0599, capacity: 1000, current_demand: 450, status: 'GREEN'  },
    { id: 2,  name: 'Almaly',             lat: 43.2567, lng: 76.9285, capacity: 1000, current_demand: 520, status: 'YELLOW' },
    { id: 3,  name: 'Bostandyk',          lat: 43.2087, lng: 76.8330, capacity: 1000, current_demand: 680, status: 'RED'    },
    { id: 4,  name: 'Auezov',             lat: 43.2235, lng: 76.8684, capacity: 1000, current_demand: 380, status: 'GREEN'  },
    { id: 5,  name: 'Nauryzbay',          lat: 43.3008, lng: 76.8440, capacity: 1000, current_demand: 420, status: 'GREEN'  },
    { id: 6,  name: 'Samal',              lat: 43.2340, lng: 76.9555, capacity: 900,  current_demand: 470, status: 'YELLOW' },
    { id: 7,  name: 'Turksib',            lat: 43.3171, lng: 76.9500, capacity: 850,  current_demand: 610, status: 'YELLOW' },
    { id: 8,  name: 'Zhetysu',            lat: 43.3382, lng: 76.9368, capacity: 760,  current_demand: 310, status: 'GREEN'  },
    { id: 9,  name: 'Alatau',             lat: 43.3722, lng: 76.8469, capacity: 820,  current_demand: 390, status: 'GREEN'  },
    { id: 10, name: 'Esentai',            lat: 43.2192, lng: 76.8900, capacity: 880,  current_demand: 560, status: 'YELLOW' },
    { id: 11, name: 'Koktem',             lat: 43.2337, lng: 76.9051, capacity: 760,  current_demand: 340, status: 'GREEN'  },
    { id: 12, name: 'Airport Corridor',   lat: 43.3512, lng: 77.0327, capacity: 950,  current_demand: 520, status: 'YELLOW' },
  ],
  stations: fallbackStations,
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
  total_demand: 5630,
  peak_load: 680,
  optimized_peak: 4410,
  reduction_percent: 21.7,
  alerts: [],
  timestamp: new Date().toISOString(),
  current_hour: new Date().getHours(),
  scenario: 'normal',
  data_source: 'fallback',
};

let cachedState: SystemState = fallbackState;
let isFetching = false;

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
    data_source: 'real',
  };
}

export async function fetchSystemState(role: UserRole = 'operator'): Promise<SystemState> {
  if (isFetching) return cachedState;
  isFetching = true;

  try {
    const endpoint = role === 'operator' ? '/ev/state' : '/stations/nearby?lat=43.2389&lng=76.8897';

    const response = await fetch(`${API_URL}${endpoint}`, {
      headers: { 'Content-Type': 'application/json' },
      signal: AbortSignal.timeout(10000),
    });

    const contentType = response.headers.get('content-type') || '';
    if (!response.ok || !contentType.includes('application/json')) {
      return fallbackState;
    }

    const payload = await response.json();

    if (role === 'user') {
      const stationsRaw = payload?.data ?? payload ?? [];
      const stations: Station[] = Array.isArray(stationsRaw)
        ? stationsRaw.map((s: any) => ({
            id: s.id,
            name: s.name || 'EV Station',
            lat: s.lat,
            lng: s.lng,
            load: s.current_load ?? s.load ?? 0,
            capacity: s.capacity ?? 150,
            status: s.status ?? 'GREEN',
            distance: s.distance_km ?? s.distance ?? 0,
            wait_time: s.queue_time ?? s.wait_time ?? 0,
            operator: s.operator,
            source: 'api',
          }))
        : fallbackStations;

      cachedState = {
        ...fallbackState,
        stations,
        data_source: 'real',
        timestamp: new Date().toISOString(),
      };
    } else {
      cachedState = normalizeBackendState(payload);
    }

    return cachedState;
  } catch (error) {
    return fallbackState;
  } finally {
    isFetching = false;
  }
}

export function getCachedState(): SystemState {
  return cachedState;
}

// ─── Subscription system ─────────────────────────────────────────────────────
let listeners: ((state: SystemState) => void)[] = [];

export function subscribeSystemState(listener: (state: SystemState) => void): () => void {
  listeners.push(listener);
  listener(cachedState);

  return () => {
    const idx = listeners.indexOf(listener);
    if (idx >= 0) listeners.splice(idx, 1);
  };
}

function emitState() {
  for (const listener of listeners) {
    listener(cachedState);
  }
}

// ─── Polling engine ──────────────────────────────────────────────────────────
let started = false;
let currentRole: UserRole = 'operator';
let pollInterval: ReturnType<typeof setInterval> | null = null;

export function startSystemEngine(role: UserRole = 'operator') {
  currentRole = role;

  fetchSystemState(role).then(emitState);

  if (started) {
    if (pollInterval) clearInterval(pollInterval);
  }
  started = true;

  const interval = role === 'operator' ? 3000 : 10000;

  pollInterval = setInterval(async () => {
    await fetchSystemState(currentRole);
    emitState();
  }, interval);
}

// ─── Debug helpers ───────────────────────────────────────────────────────────
export async function getRawData() {
  try {
    const response = await fetch(`${API_URL}/ev/stations`);
    if (response.ok) return await response.json();
  } catch {}
  return null;
}

export async function setDemoScenario(scenario: string) {
  try {
    await fetch(`${API_URL}/ev/scenario`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ scenario }),
    });
    await fetchSystemState(currentRole);
  } catch {}
}

// ─── XGBoost forecast helper ─────────────────────────────────────────────────
export async function fetchZoneForecast(zoneId: number, hours = 24) {
  try {
    const response = await fetch(`${API_URL}/forecast/zone/${zoneId}?hours=${hours}`, {
      signal: AbortSignal.timeout(8000),
    });
    if (!response.ok) return null;
    const payload = await response.json();
    return payload?.data ?? payload;
  } catch {
    return null;
  }
}
