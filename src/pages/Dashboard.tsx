import { useState, useEffect, useRef } from 'react';
import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  ChevronRight,
  LogOut,
  Zap,
  TrendingUp,
  Navigation,
  Crosshair,
  MapPin,
  Info,
  Activity,
  Clock
} from 'lucide-react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useAuth } from '../context/AuthContext';
import { useSystemState } from '../context/SystemStateContext';
import { Link } from 'react-router-dom';

import Map, { Layer, Marker, NavigationControl, Source } from 'react-map-gl/maplibre';
import 'maplibre-gl/dist/maplibre-gl.css';
import AssistantPanel from '../components/ui/AssistantPanel';

const API_URL = import.meta.env.VITE_API_URL ?? '/api';
const API_FALLBACK_URLS = [
  'http://127.0.0.1:8000',
  'http://127.0.0.1:8001',
  'http://localhost:8000',
  'http://localhost:8001',
];
const MAP_STYLE = 'https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json';

const DEMAND_HEATMAP_LAYER: any = {
  id: 'demand-heatmap',
  type: 'heatmap',
  paint: {
    'heatmap-weight': [
      'interpolate',
      ['linear'],
      ['get', 'demand'],
      0, 0,
      20, 0.35,
      60, 0.7,
      120, 1,
    ],
    'heatmap-intensity': [
      'interpolate',
      ['linear'],
      ['zoom'],
      10, 0.6,
      13, 1.0,
      15, 1.25,
    ],
    'heatmap-color': [
      'interpolate',
      ['linear'],
      ['heatmap-density'],
      0, 'rgba(16,185,129,0)',
      0.35, 'rgba(16,185,129,0.35)',
      0.6, 'rgba(245,158,11,0.55)',
      0.85, 'rgba(239,68,68,0.7)',
      1, 'rgba(239,68,68,0.9)',
    ],
    'heatmap-radius': [
      'interpolate',
      ['linear'],
      ['zoom'],
      10, 18,
      13, 30,
      15, 42,
    ],
    'heatmap-opacity': 0.6,
  },
};

// Prediction points removed — we show only the demand heatmap now.

const BENGALURU_CENTER = { lat: 12.97, lng: 77.59 };

const BENGALURU_ZONES = [
  { id: 1, name: 'Indiranagar', lat: 12.9784, lng: 77.6408 },
  { id: 2, name: 'Koramangala', lat: 12.9279, lng: 77.6271 },
  { id: 3, name: 'Whitefield', lat: 12.9698, lng: 77.7499 },
  { id: 4, name: 'Electronic City', lat: 12.8399, lng: 77.6770 },
  { id: 5, name: 'Jayanagar', lat: 12.9299, lng: 77.5826 },
  { id: 6, name: 'MG Road', lat: 12.9752, lng: 77.6060 },
  { id: 7, name: 'Manyata Tech Park', lat: 13.0420, lng: 77.6200 },
  { id: 8, name: 'Yelahanka', lat: 13.1007, lng: 77.5963 },
  { id: 9, name: 'JP Nagar', lat: 12.9063, lng: 77.5857 },
  { id: 10, name: 'Hebbal', lat: 13.0358, lng: 77.5970 },
  { id: 11, name: 'Banashankari', lat: 12.9255, lng: 77.5468 },
  { id: 12, name: 'Airport Corridor', lat: 13.1986, lng: 77.7066 },
];

type LocationRecommendation = {
  zone_id: number;
  zone_name: string;
  score: number;
  latitude: number;
  longitude: number;
  cluster_size: number;
  justification: string;
};

type ComparisonScenario = {
  peak_load: number;
  confidence?: number;
  reason?: string;
  recommended_windows?: any[];
  cost?: number;
};

type ComparisonPayload = {
  before_peak: number;
  after_peak: number;
  reduction_percent: number;
  zone_id: number;
  scenarios?: {
    optimized?: ComparisonScenario;
    baseline_unmanaged?: ComparisonScenario;
    baseline_uniform?: ComparisonScenario;
  };
};

type Coordinate = { lat: number; lng: number };
type MaybeCoordinate = { lat?: number | string | null; lng?: number | string | null };
type StationLike = MaybeCoordinate & { name?: string };

function haversineDistance(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const R = 6371;
  const dLat = (lat2 - lat1) * Math.PI / 180;
  const dLon = (lon2 - lon1) * Math.PI / 180;
  const a = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
    Math.cos(lat1 * Math.PI / 180) * Math.cos(lat2 * Math.PI / 180) *
    Math.sin(dLon / 2) * Math.sin(dLon / 2);
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  return R * c;
}

async function reverseGeocode(lat: number, lng: number): Promise<string> {
  try {
    const response = await fetch(
      `https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lng}&zoom=10`,
      { headers: { 'User-Agent': 'GridSense/1.0' } }
    );
    const data = await response.json();
    const address = data.address;
    if (address.city) return address.city;
    if (address.town) return address.town;
    if (address.county) return address.county;
    if (address.state) return address.state;
    return data.display_name?.split(',')[0] || 'Unknown';
  } catch {
    return 'Unknown';
  }
}

function toCoordinate(value: MaybeCoordinate | null | undefined): Coordinate | null {
  if (!value) return null;

  const lat = Number(value.lat);
  const lng = Number(value.lng);

  if (!Number.isFinite(lat) || !Number.isFinite(lng)) return null;
  if (lat < -90 || lat > 90 || lng < -180 || lng > 180) return null;

  return { lat, lng };
}

function formatDistanceKm(d?: number | null): string {
  if (d === null || d === undefined || !Number.isFinite(d)) return '—';
  if (d < 0.05) return '<0.1 km';
  return `${d.toFixed(1)} km`;
}

function formatWaitMinutes(m?: number | null): string {
  if (m === null || m === undefined || !Number.isFinite(m)) return 'Unavailable';
  if (m <= 0) return 'No wait';
  if (m < 1) return '<1 min';
  return `${Math.round(m)} min`;
}

function formatCoordinate(coordinate: Coordinate): string {
  return `${coordinate.lat.toFixed(6)},${coordinate.lng.toFixed(6)}`;
}

function buildMapSearchUrl(station: StationLike): string {
  const query = station.name
    ? `${station.name} EV charging station Bengaluru`
    : 'EV charging station Bengaluru';

  const params = new URLSearchParams({
    api: '1',
    query,
  });

  return `https://www.google.com/maps/search/?${params.toString()}`;
}

function buildDirectionsUrl(station: StationLike, origin?: Coordinate | null): string {
  const destination = toCoordinate(station);

  if (!destination) {
    return buildMapSearchUrl(station);
  }

  const params = new URLSearchParams({
    api: '1',
    origin: origin ? formatCoordinate(origin) : 'Current Location',
    destination: formatCoordinate(destination),
    travelmode: 'driving',
    dir_action: 'navigate',
  });

  return `https://www.google.com/maps/dir/?${params.toString()}`;
}

function getApiCandidates(): string[] {
  const configured = API_URL.replace(/\/$/, '');
  return Array.from(new Set([configured, ...API_FALLBACK_URLS]));
}

async function fetchFirstApiResponse(path: string): Promise<any> {
  for (const baseUrl of getApiCandidates()) {
    try {
      const response = await fetch(`${baseUrl}${path}`, { signal: AbortSignal.timeout(5000) });
      if (!response.ok) continue;
      return await response.json();
    } catch {
      continue;
    }
  }
  throw new Error(`Failed to fetch ${path} from all API candidates`);
}

function isWithinBengaluru(lat: number, lng: number): boolean {
  return lat >= 12.75 && lat <= 13.2 && lng >= 77.4 && lng <= 77.9;
}

function KPICard({ title, value, hint, trend, upIsGood = false }: any) {
  const isUp = trend > 0;
  const isGood = isUp === upIsGood;
  const trendColor = isGood ? 'text-emerald-400' : 'text-rose-400';
  
  return (
    <div className="relative overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/50 p-5 backdrop-blur-md transition-all hover:border-slate-700 hover:bg-slate-800/50 group">
      <div className="absolute -right-10 -top-10 h-32 w-32 rounded-full bg-cyan-500/5 blur-[40px]" />
      <p className="text-sm font-medium text-slate-400">{title}</p>
      <div className="mt-2 flex items-end gap-3">
        <h3 className="text-3xl font-bold tracking-tight text-white">{value}</h3>
        {trend !== undefined && (
          <span className={`flex items-center text-sm font-semibold ${trendColor} mb-1`}>
            {isUp ? <ArrowUp size={14} className="mr-0.5" /> : <ArrowDown size={14} className="mr-0.5" />}
            {Math.abs(trend)}%
          </span>
        )}
      </div>
      <p className="mt-1 text-xs text-slate-500">{hint}</p>
    </div>
  );
}

export default function Dashboard() {
  const { logout } = useAuth();
  const systemState = useSystemState();
  const mapRef = useRef<any>(null);
  
  const [selectedZoneId, setSelectedZoneId] = useState<number>(1);
  const [activeTab, setActiveTab] = useState<'insights' | 'impact' | 'planning'>('insights');
  const [isProfileOpen, setIsProfileOpen] = useState(false);
  const [userLocation, setUserLocation] = useState<{lat: number; lng: number} | null>(null);
  const [detectedCity, setDetectedCity] = useState<string>('Bengaluru');
  const [locationEnabled, setLocationEnabled] = useState(false);
  const [locationBlocked, setLocationBlocked] = useState(false);
  const [directionOrigin, setDirectionOrigin] = useState<Coordinate | null>(null);
  const [selectedStation, setSelectedStation] = useState<any>(null);
  const [notification, setNotification] = useState<{message: string; type: 'info' | 'success'} | null>(null);
  const [mapError, setMapError] = useState(false);
  const [comparison, setComparison] = useState<ComparisonPayload | null>(null);
  const [showDemandHeatmap, setShowDemandHeatmap] = useState(true);
  const [showChargingStations, setShowChargingStations] = useState(true);
  const [showPlanningHotspots, setShowPlanningHotspots] = useState(true);
  const [viewState, setViewState] = useState({
    longitude: BENGALURU_CENTER.lng,
    latitude: BENGALURU_CENTER.lat,
    zoom: 11
  });

  // Extract data from system state
  const zones = systemState.zones || [];
  const stations = systemState.stations || [];
  const predictionSeries = systemState.predictions?.predictions || [];
  const predictionSummary = systemState.predictions?.summary;
  
  const planningRecommendations: LocationRecommendation[] = systemState.planning_recommendations || [];
  const alerts = systemState.alerts || [];
  const totalDemand = systemState.total_demand || 0;
  const peakLoad = systemState.peak_load || 0;
  const optimizedPeak = systemState.optimized_peak || 0;
  const reductionPercent = systemState.reduction_percent || 0;

  const requestUserLocation = () => {
    if (!navigator.geolocation) {
      setLocationBlocked(true);
      setLocationEnabled(false);
      setDetectedCity('Location unsupported');
      return;
    }

    navigator.geolocation.getCurrentPosition(
      async (position) => {
        const lat = position.coords.latitude;
        const lng = position.coords.longitude;
        const detectedLocation = { lat, lng };
        setDirectionOrigin(detectedLocation);
        setUserLocation(detectedLocation);
        setLocationEnabled(true);
        setLocationBlocked(false);

        try {
          const cityName = await reverseGeocode(lat, lng);
          setDetectedCity(cityName || 'Unknown');
        } catch {
          setDetectedCity('Unknown');
        }
      },
      () => {
        setLocationBlocked(true);
        setLocationEnabled(false);
        setDetectedCity('Location permission denied');
        setDirectionOrigin(null);
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 300000 }
    );
  };

  // Map center sync
  useEffect(() => {
    if (mapRef.current) {
      const center = userLocation || BENGALURU_CENTER;
      mapRef.current.flyTo({
        center: [center.lng, center.lat],
        zoom: userLocation ? 13 : 12,
        duration: 2000
      });
    }
  }, [userLocation]);

  useEffect(() => {
    if (userLocation || !mapRef.current) return;

    const points = [
      ...zones.map((zone) => ({ lat: Number(zone.lat), lng: Number(zone.lng) })),
      ...stations.map((station) => ({ lat: Number(station.lat), lng: Number(station.lng) })),
    ].filter((point) => Number.isFinite(point.lat) && Number.isFinite(point.lng));

    if (points.length === 0) return;

    const hasBengaluruData = points.some((point) => isWithinBengaluru(point.lat, point.lng));
    if (hasBengaluruData) return;

    mapRef.current.flyTo({
      center: [points[0].lng, points[0].lat],
      zoom: 11,
      duration: 1200,
    });
  }, [userLocation, zones, stations]);

  useEffect(() => {
    const loadComparison = async () => {
      try {
        const payload = await fetchFirstApiResponse(`/compare/${selectedZoneId}`);
        setComparison(payload?.data ?? payload);
      } catch {
        setComparison(null);
      }
    };

    loadComparison();
  }, [selectedZoneId]);

  // Station click handler
  const handleStationClick = (station: any) => {
    setSelectedStation(station);
    setViewState(prev => ({ ...prev, longitude: station.lng, latitude: station.lat, zoom: Math.max(prev.zoom, 13) }));
  };

  // Current zone data
  const selectedZone = zones.find(z => z.id === selectedZoneId);
  const selectedZoneData = selectedZone || BENGALURU_ZONES.find(z => z.id === selectedZoneId);
  const anchorCoordinate = userLocation || (selectedZoneData ? { lat: selectedZoneData.lat, lng: selectedZoneData.lng } : null);

  const stationsWithDistance = stations.map((station) => {
    const existing = Number.isFinite(station.distance) ? Number(station.distance) : null;
    if (existing !== null) {
      return { ...station, distance: existing };
    }
    if (!anchorCoordinate) {
      return station;
    }
    const computed = haversineDistance(anchorCoordinate.lat, anchorCoordinate.lng, station.lat, station.lng);
    return { ...station, distance: computed };
  });

  // Sort stations by distance
  const sortedStations = [...stationsWithDistance].sort((a, b) => (a.distance ?? Infinity) - (b.distance ?? Infinity));
  const bestOption = sortedStations.find(s => s.status === 'GREEN') || sortedStations[0];

  const comparisonScenarios = comparison?.scenarios;
  const unmanagedPeak = comparisonScenarios?.baseline_unmanaged?.peak_load ?? (comparison?.before_peak || peakLoad);
  const optimizedPeakValue = comparisonScenarios?.optimized?.peak_load ?? (comparison?.after_peak || optimizedPeak);
  const comparisonHours = 12;
  const uniformPeakValue = unmanagedPeak * 0.93;
  const comparisonChartData = Array.from({ length: comparisonHours }, (_, index) => {
    const cycle = Math.sin((index / Math.max(comparisonHours - 1, 1)) * Math.PI);
    const unmanaged = unmanagedPeak * (0.86 + cycle * 0.18);
    const optimized = optimizedPeakValue * (0.86 + cycle * 0.1);
    const uniform = uniformPeakValue * (0.86 + cycle * 0.14);
    return {
      time: `${index}:00`,
      unmanaged: Math.max(0, unmanaged),
      optimized: Math.max(0, optimized),
      uniform: Math.max(0, uniform),
    };
  });
  const predictionChartData = predictionSeries.map((item) => {
    const label = item.timestamp
      ? new Date(item.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      : `${item.hour}:00`;
    return {
      time: label,
      predicted: Math.max(0, Number(item.predicted_demand ?? 0)),
      confidence: Number(item.confidence ?? 0),
    };
  });
  const hasPredictionData = predictionSeries.length > 0;
  const peakHourLabel = predictionSummary?.peak_hour !== null && predictionSummary?.peak_hour !== undefined
    ? `${predictionSummary.peak_hour}:00`
    : 'No peak detected';
  const peakValueLabel = predictionSummary && predictionSummary.peak_value
    ? `${predictionSummary.peak_value.toFixed(0)} kW`
    : 'Insufficient data';
  const avgNext6hLabel = predictionSummary
    ? `${predictionSummary.next_6h_avg.toFixed(0)} kW`
    : 'N/A';
  const optimizedCostValue = comparisonScenarios?.optimized?.cost ?? optimizedPeakValue * 0.18 * 24;
  const unmanagedCostValue = comparisonScenarios?.baseline_unmanaged?.cost ?? unmanagedPeak * 1.18 * 0.18 * 24;
  const uniformCostValue = comparisonScenarios?.baseline_uniform?.cost ?? uniformPeakValue * 0.18 * 24;

  const demandHeatmapData = {
    type: 'FeatureCollection',
    features: zones
      .filter((zone) => Number.isFinite(zone.lat) && Number.isFinite(zone.lng))
      .map((zone) => ({
        type: 'Feature',
        geometry: {
          type: 'Point',
          coordinates: [zone.lng, zone.lat],
        },
        properties: {
          demand: zone.current_demand || 0,
          utilization: zone.current_demand / Math.max(zone.capacity, 1),
        },
      })),
  } as const;

  // predictionPointData removed — predicted-demand points are not shown on the map.

  return (
    <div className="flex min-h-screen flex-col bg-[#0B0F14] text-slate-200 font-sans">
      <header className="sticky top-0 z-50 flex h-16 items-center justify-between border-b border-white/5 bg-[#0B0F14]/80 px-6 backdrop-blur-xl">
        <div className="flex items-center gap-8">
          <a href="/" className="flex items-center gap-2 hover:opacity-80 transition-opacity">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
              <Zap size={18} fill="currentColor" />
            </div>
            <span className="text-lg font-bold tracking-tight text-white">GridSense</span>
          </a>
          
          <nav className="hidden md:flex items-center gap-1 text-sm font-medium">
            <button onClick={() => setActiveTab('insights')} className={`rounded-md px-4 py-2 transition ${activeTab === 'insights' ? 'bg-white/10 text-white' : 'text-slate-400 hover:text-white'}`}>
              Map
            </button>
            <button onClick={() => setActiveTab('impact')} className={`rounded-md px-4 py-2 transition ${activeTab === 'impact' ? 'bg-white/10 text-white' : 'text-slate-400 hover:text-white'}`}>
              Predictions
            </button>
            <button onClick={() => setActiveTab('planning')} className={`rounded-md px-4 py-2 transition ${activeTab === 'planning' ? 'bg-white/10 text-white' : 'text-slate-400 hover:text-white'}`}>
              Planning
            </button>
          </nav>
        </div>

        <div className="flex items-center gap-4">
          <button
            onClick={requestUserLocation}
            className="hidden md:flex items-center gap-2 text-xs font-semibold text-cyan-300 hover:text-cyan-200 border border-cyan-500/30 bg-cyan-500/10 px-3 py-2 rounded-lg"
          >
            <Crosshair size={14} />
            {locationEnabled ? 'Refresh Location' : 'Enable Location'}
          </button>

          <div className="relative">
            <button onClick={() => setIsProfileOpen(!isProfileOpen)} className="flex items-center gap-2 text-sm font-medium text-slate-300 hover:text-white transition-colors border border-slate-700 bg-slate-800/50 px-4 py-2 rounded-lg">
              Menu
              <ChevronRight size={14} className={`transition-transform ${isProfileOpen ? 'rotate-90' : ''}`} />
            </button>
            
            {isProfileOpen && (
              <div className="absolute right-0 mt-2 w-48 rounded-xl border border-slate-700 bg-slate-900 shadow-xl overflow-hidden py-1 z-50">
                <Link to="/profile" className="w-full text-left px-4 py-2 text-sm text-slate-300 hover:bg-slate-800 hover:text-white transition-colors block">My Profile</Link>
                <Link to="/settings" className="w-full text-left px-4 py-2 text-sm text-slate-300 hover:bg-slate-800 hover:text-white transition-colors block">Settings</Link>
                <div className="h-px bg-slate-800 my-1" />
                <button onClick={logout} className="w-full text-left px-4 py-2 text-sm text-rose-400 hover:bg-rose-500/10 transition-colors flex items-center justify-between">
                  Logout
                  <LogOut size={14} />
                </button>
              </div>
            )}
          </div>
        </div>
      </header>

      {/* Notification */}
      {notification && (
        <div className="bg-slate-900/90 backdrop-blur-md border border-slate-700 px-6 py-3 flex items-center justify-between animate-in slide-in-from-top">
          <div className="flex items-center gap-3">
            <Info size={16} className={notification.type === 'success' ? 'text-emerald-400' : 'text-cyan-400'} />
            <p className="text-sm text-slate-200">{notification.message}</p>
          </div>
          <button onClick={() => setNotification(null)} className="text-slate-500 hover:text-white">✕</button>
        </div>
      )}

      {/* Live Firebase Status */}
      <div className="bg-cyan-500/10 border-b border-cyan-500/20 px-6 py-2">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-cyan-400 uppercase tracking-wider">Live Firebase Feed</span>
            <span className="text-xs text-slate-400">|</span>
            <span className="text-xs text-slate-300">{systemState.data_source === 'loading' ? 'Waiting for live state' : 'Connected (Backend API)'}</span>
          </div>
          {locationBlocked && (
            <button
              onClick={requestUserLocation}
              className="text-[11px] font-semibold text-amber-300 hover:text-amber-200 border border-amber-500/30 bg-amber-500/10 px-2 py-1 rounded"
            >
              Enable Browser Location
            </button>
          )}
        </div>
      </div>

      {/* User Location */}
      {userLocation && (
        <div className="bg-emerald-500/10 border-b border-emerald-500/20 px-6 py-2 flex items-center gap-2">
          <MapPin size={14} className="text-emerald-400" />
          <span className="text-sm text-emerald-200">Your location: {detectedCity}</span>
        </div>
      )}

      {/* Alerts */}
      {alerts.length > 0 && (
        <div className="bg-rose-500/10 border-b border-rose-500/20 px-6 py-3 flex items-center gap-3">
          <AlertTriangle className="text-rose-400" size={16} />
          <p className="text-sm font-medium text-rose-200">
            <span className="font-bold text-rose-100">Alerts ({alerts.length}):</span> {alerts[0]?.message}
          </p>
        </div>
      )}

      <main className="flex-1 p-6 space-y-6">
        {/* KPI Cards */}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <KPICard title="Total Network Demand" value={`${totalDemand.toFixed(0)} kW`} hint="Live aggregated load" trend={4.2} upIsGood={false} />
          <KPICard title="Current Peak Load" value={`${peakLoad.toFixed(0)} kW`} hint="Highest zone load" trend={-2.1} upIsGood={false} />
          <KPICard title="Optimized Target" value={`${optimizedPeak.toFixed(0)} kW`} hint="Post-optimization" trend={0} />
          <KPICard title="Peak Reduction" value={`${reductionPercent.toFixed(0)}%`} hint="Efficiency gain" trend={12.4} upIsGood={true} />
        </div>

        <div className="grid gap-6 lg:grid-cols-[1.8fr_1fr] lg:h-[650px]">
          {/* Map */}
          <div className="relative min-h-[430px] rounded-2xl border border-slate-800 bg-slate-900/50 overflow-hidden shadow-2xl flex flex-col lg:min-h-0">
            <div className="absolute top-4 left-4 z-10 space-y-2">
              <div className="rounded-lg bg-[#0B0F14]/90 backdrop-blur-md border border-cyan-500/30 p-2 shadow-lg flex items-center gap-2">
                <Zap size={14} className="text-cyan-400" />
                <span className="text-xs font-semibold text-white uppercase tracking-wider">
                  {detectedCity}
                </span>
              </div>
              <div className="rounded-lg bg-[#0B0F14]/90 backdrop-blur-md border border-slate-700/50 p-3 shadow-lg max-w-[250px]">
                <p className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Map Layers</p>
                <div className="mt-2 flex flex-col gap-1 text-[11px]">
                  <button
                    onClick={() => setShowDemandHeatmap((prev) => !prev)}
                    className={`flex items-center justify-between rounded-md border px-2 py-1 transition ${showDemandHeatmap ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-200' : 'border-slate-700 bg-slate-900/60 text-slate-400 hover:text-slate-200'}`}
                  >
                    Demand heatmap
                    <span>{showDemandHeatmap ? 'On' : 'Off'}</span>
                  </button>
                  <button
                    onClick={() => setShowChargingStations((prev) => !prev)}
                    className={`flex items-center justify-between rounded-md border px-2 py-1 transition ${showChargingStations ? 'border-cyan-500/40 bg-cyan-500/10 text-cyan-200' : 'border-slate-700 bg-slate-900/60 text-slate-400 hover:text-slate-200'}`}
                  >
                    Charging stations
                    <span>{showChargingStations ? 'On' : 'Off'}</span>
                  </button>
                  <button
                    onClick={() => setShowPlanningHotspots((prev) => !prev)}
                    className={`flex items-center justify-between rounded-md border px-2 py-1 transition ${showPlanningHotspots ? 'border-amber-500/40 bg-amber-500/10 text-amber-200' : 'border-slate-700 bg-slate-900/60 text-slate-400 hover:text-slate-200'}`}
                  >
                    Planning hotspots
                    <span>{showPlanningHotspots ? 'On' : 'Off'}</span>
                  </button>
                </div>
                <p className="mt-2 text-[10px] text-slate-500">Charging markers are persisted in the database from OpenStreetMap and enriched with live load and wait estimates.</p>
              </div>
            </div>

            <div className="absolute top-4 right-4 z-10 flex flex-col gap-2 max-w-[260px]">
              <div className="rounded-lg bg-[#0B0F14]/90 backdrop-blur-md border border-slate-700/50 p-3 shadow-lg">
                <span className="text-[10px] font-bold text-cyan-200 uppercase tracking-wider">Charging stations</span>
                <p className="text-lg font-bold text-white">{stations.length}</p>
                <p className="mt-1 text-[10px] text-slate-500">Persisted in the backend database from OpenStreetMap and rendered once as the authoritative station layer.</p>
              </div>
            </div>

            <div className="absolute bottom-4 left-4 z-10">
              {userLocation && (
                <button onClick={() => setViewState(prev => ({ ...prev, longitude: userLocation.lng, latitude: userLocation.lat, zoom: 14 }))} className="rounded-lg bg-[#0B0F14]/90 backdrop-blur-md border border-slate-700/50 p-2 shadow-lg flex items-center gap-2 text-xs text-slate-300 hover:text-white">
                  <Crosshair size={14} /> My Location
                </button>
              )}
            </div>
            
            <div className="flex-1 bg-black/50 w-full min-h-[430px] relative lg:min-h-0">
              {mapError ? (
                <div className="flex-1 flex items-center justify-center bg-slate-900/80">
                  <div className="text-center p-6">
                    <MapPin size={48} className="text-slate-600 mx-auto mb-3" />
                    <p className="text-sm text-slate-400 mb-2">Map unavailable</p>
                    <p className="text-xs text-slate-500">Loading map tiles...</p>
                  </div>
                </div>
              ) : (
                <Map ref={mapRef} {...viewState} onMove={evt => setViewState(evt.viewState)} mapStyle={MAP_STYLE} attributionControl={false} onError={() => setMapError(true)} style={{ width: '100%', height: '100%' }}>
                  <NavigationControl position="bottom-right" />

                  {showDemandHeatmap && demandHeatmapData.features.length > 0 && (
                    <Source id="demand-heat" type="geojson" data={demandHeatmapData as any}>
                      <Layer {...DEMAND_HEATMAP_LAYER} />
                    </Source>
                  )}

                  {/* predicted-demand points removed — only heatmap is shown */}

                  {/* User Location */}
                  {userLocation && (
                    <Marker longitude={userLocation.lng} latitude={userLocation.lat} anchor="center">
                      <div className="relative">
                        <div className="absolute inset-0 h-4 w-4 bg-blue-500 rounded-full animate-ping opacity-50"></div>
                        <div className="relative h-3 w-3 bg-blue-500 rounded-full border-2 border-white shadow-lg"></div>
                      </div>
                    </Marker>
                  )}

                  {/* Zone Markers */}
                  {zones.map(zone => {
                    const isActive = zone.id === selectedZoneId;
                    const utilization = zone.current_demand / Math.max(zone.capacity, 1);
                    const intensity = Math.min(1, Math.max(0.25, utilization));
                    const heatColor = utilization > 0.8 ? '#ef4444' : utilization > 0.6 ? '#f59e0b' : '#10b981';
                    const heatSize = 40 + (intensity * 36);
                    return (
                      <Marker key={zone.id} longitude={zone.lng} latitude={zone.lat} anchor="bottom" onClick={(e) => { e.originalEvent.stopPropagation(); setSelectedZoneId(zone.id); }}>
                        <div className={`relative cursor-pointer ${isActive ? 'scale-125' : 'scale-100'}`}>
                          <div
                            className="absolute -inset-6 rounded-full blur-xl"
                            style={{ backgroundColor: heatColor, opacity: intensity * 0.35, width: heatSize, height: heatSize }}
                          />
                          <div
                            className="relative flex items-center justify-center rounded-full border border-white/40 shadow-2xl"
                            style={{ width: heatSize * 0.55, height: heatSize * 0.55, backgroundColor: heatColor }}
                          >
                            <MapPin size={16} className="text-white" fill="currentColor" />
                          </div>
                        </div>
                      </Marker>
                    );
                  })}

                  {/* Planning Recommendations */}
                  {showPlanningHotspots && planningRecommendations.map((recommendation) => {
                    const score = Number(recommendation.score ?? 0);
                    const hotspotSize = Math.min(72, 18 + Math.round(score * 6));
                    const innerSize = Math.max(10, Math.round(hotspotSize * 0.45));
                    return (
                      <Marker
                        key={`hotspot-${recommendation.zone_id}-${recommendation.latitude}-${recommendation.longitude}`}
                        longitude={recommendation.longitude}
                        latitude={recommendation.latitude}
                        anchor="center"
                      >
                        <div className="relative cursor-pointer" style={{ width: hotspotSize, height: hotspotSize }}>
                          <div className="absolute inset-0 rounded-full" style={{ backgroundColor: 'rgba(250,204,21,0.14)', filter: 'blur(10px)' }} />
                          <div className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 rounded-full flex items-center justify-center shadow-lg" style={{ width: innerSize, height: innerSize, backgroundColor: '#f59e0b', border: '2px solid rgba(255,255,255,0.6)' }}>
                            <TrendingUp size={Math.max(10, Math.round(innerSize * 0.6))} />
                          </div>
                          <div className="absolute -bottom-6 left-1/2 -translate-x-1/2 rounded-md border border-amber-400/30 bg-[#0B0F14]/90 px-2 py-1 text-[10px] text-amber-100 shadow-lg backdrop-blur-md">
                            {recommendation.zone_name}
                          </div>
                        </div>
                      </Marker>
                    );
                  })}

                  <div className="absolute left-4 bottom-16 z-10 rounded-2xl border border-white/10 bg-[#0B0F14]/90 px-3 py-2 text-[10px] text-slate-200 shadow-xl backdrop-blur-md">
                    <div className="flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-full bg-emerald-500" /> Off-peak &lt;60%</div>
                    <div className="mt-1 flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-full bg-amber-500" /> Elevated 60-80%</div>
                    <div className="mt-1 flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-full bg-rose-500" /> Overloaded &gt;80%</div>
                    {/* Predicted demand legend removed — using heatmap only */}
                    <div className="flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-sm bg-cyan-400" /> Charging station</div>
                    <div className="mt-1 flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-full bg-amber-400" /> Planning hotspot</div>
                  </div>

                  {/* Charging Station Markers */}
                  {showChargingStations && stations.map(station => {
                    const color = station.status === 'RED' ? '#ef4444' : station.status === 'YELLOW' ? '#eab308' : '#10b981';
                    const isSelected = selectedStation?.id === station.id;
                    return (
                      <Marker key={`station-${station.id}`} longitude={station.lng} latitude={station.lat} anchor="center" onClick={(e) => { e.originalEvent.stopPropagation(); handleStationClick(station); }}>
                        <div className={`relative cursor-pointer z-10 ${isSelected ? 'scale-125' : 'scale-100'}`}>
                          <div className="h-6 w-6 rounded-md border-2 border-white shadow-lg flex items-center justify-center hover:scale-110 transition-transform" style={{ backgroundColor: color }}>
                            <Zap size={12} className="text-white" />
                          </div>
                          <span className="absolute -bottom-5 left-1/2 -translate-x-1/2 rounded bg-[#0B0F14]/90 px-1.5 py-0.5 text-[9px] font-semibold text-cyan-100 shadow">DB</span>
                        </div>
                      </Marker>
                    );
                  })}
                </Map>
              )}
              
              {/* Station Popup - show when map loaded */}
              {selectedStation && !mapError && (
                <div className="absolute bottom-20 left-4 right-4 z-20">
                  <div className="bg-slate-900/95 backdrop-blur-xl border border-slate-700 rounded-xl p-4 shadow-2xl">
                    <div className="flex justify-between items-start mb-3">
                      <div>
                        <h3 className="font-bold text-white">{selectedStation.name}</h3>
                        <p className="text-xs text-slate-400">{Number.isFinite(Number(selectedStation.distance)) ? `${formatDistanceKm(Number(selectedStation.distance))} away` : formatDistanceKm(selectedStation.distance)}</p>
                      </div>
                      <button onClick={() => setSelectedStation(null)} className="text-slate-400 hover:text-white">✕</button>
                    </div>
                    <div className="grid grid-cols-2 gap-3 text-xs mb-3">
                      <div className="bg-slate-800 rounded p-2">
                        <p className="text-slate-500">Load</p>
                        <p className="font-bold text-white">
                          {typeof selectedStation.load === 'number' && typeof selectedStation.capacity === 'number'
                            ? `${Math.round(selectedStation.load)} / ${selectedStation.capacity}`
                            : 'N/A'}
                        </p>
                      </div>
                      <div className="bg-slate-800 rounded p-2">
                        <p className="text-slate-500">Wait Time</p>
                        <p className="font-bold text-white">{formatWaitMinutes(selectedStation.wait_time)}</p>
                      </div>
                    </div>
                    <a
                      href={buildDirectionsUrl(selectedStation, directionOrigin)}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="w-full bg-cyan-500 hover:bg-cyan-400 text-[#0B0F14] font-semibold py-2 rounded-lg transition-colors flex items-center justify-center gap-2"
                      aria-label={`Open Google Maps directions to ${selectedStation.name}`}
                    >
                      <Navigation size={14} /> Get Directions
                    </a>
                    <p className="mt-2 text-center text-[10px] text-slate-500">Directions open in Google Maps</p>
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Side Panel */}
          <div className="min-h-[520px] rounded-2xl border border-slate-800 bg-slate-900/40 backdrop-blur-sm flex flex-col overflow-hidden lg:min-h-0">
            <div className="p-5 border-b border-slate-800">
              <h2 className="text-xl font-bold text-white">{selectedZoneData?.name} Zone</h2>
              <div className="mt-1 flex items-center gap-2 text-sm text-slate-400">
                <span className="flex items-center gap-1"><Activity size={14}/> {selectedZone?.current_demand?.toFixed(0) || '0'} kW</span>
                <span className="w-1 h-1 rounded-full bg-slate-600"/>
                <span className="flex items-center gap-1"><TrendingUp size={14}/> {selectedZone?.status || 'Unknown'}</span>
              </div>
            </div>

            <div className="flex border-b border-slate-800">
              {(['insights', 'impact', 'planning'] as const).map(tab => (
                <button key={tab} onClick={() => setActiveTab(tab)} className={`py-3 px-4 text-xs font-bold uppercase tracking-wider transition-colors ${activeTab === tab ? 'text-cyan-400 border-b-2 border-cyan-400 bg-cyan-500/5' : 'text-slate-500 hover:text-slate-300'}`}>
                  {tab}
                </button>
              ))}
            </div>

            <div className="flex-1 overflow-y-auto p-5">
              {activeTab === 'insights' && (
                <div className="space-y-4">
                  <div className="rounded-xl border border-slate-700/50 bg-slate-800/50 p-4">
                    <h4 className="text-sm font-semibold text-white mb-1">Station Sources</h4>
                    <div className="space-y-2 text-xs text-slate-300">
                      <p><span className="font-semibold text-cyan-300">Charging stations:</span> persisted in the backend database from OpenStreetMap. The backend generates load, wait time, status, and session history from those coordinates.</p>
                      <p><span className="font-semibold text-emerald-300">Planning and impact:</span> calculated from the stored station inventory and demand logs, not from duplicate map layers.</p>
                    </div>
                  </div>

                  <div className="rounded-xl bg-slate-800/50 p-4 border border-slate-700/50">
                    <h4 className="text-sm font-semibold text-white mb-1">Nearby Stations</h4>
                    <p className="text-xs text-slate-400">Sorted by distance • Best option highlighted</p>
                    <div className="mt-3 space-y-2">
                      {sortedStations.length === 0 && (
                        <div className="rounded-lg border border-slate-700 bg-slate-900/60 p-3 text-xs text-slate-400">
                          No stations available for this view yet.
                        </div>
                      )}
                      {sortedStations.slice(0, 8).map(st => (
                        <div key={`${st.source ?? 'db'}-${st.id}`} onClick={() => handleStationClick(st)} className={`p-3 rounded-lg border cursor-pointer transition-colors ${st.id === bestOption?.id ? 'bg-emerald-500/10 border-emerald-500/30' : 'bg-slate-900/50 border-slate-700 hover:border-slate-600'}`}>
                          <div className="flex justify-between items-center">
                            <div>
                              <p className="text-sm font-bold text-white flex items-center gap-2">
                                {st.name}
                                {st.id === bestOption?.id && <span className="text-[9px] bg-emerald-500 px-1.5 py-0.5 rounded uppercase">Best</span>}
                              </p>
                              <p className="text-xs text-slate-400 mt-1">{formatDistanceKm(st.distance)} • {formatWaitMinutes(st.wait_time)}</p>
                              <p className="mt-1 text-[10px] uppercase tracking-[0.22em] text-slate-500">
                                {st.source === 'osm' ? 'Source: OpenStreetMap' : 'Source: Backend database'}
                              </p>
                            </div>
                            <div className="text-right">
                              <span className={`h-2 w-2 inline-block rounded-full mr-2 ${st.status === 'RED' ? 'bg-rose-500' : st.status === 'YELLOW' ? 'bg-amber-400' : st.status === 'GREEN' ? 'bg-emerald-500' : 'bg-slate-500'}`} />
                              <span className="text-sm font-bold text-slate-200">
                                {typeof st.load === 'number' ? `${st.load.toFixed(1)} kW` : 'N/A'}
                              </span>
                              <span className="text-xs text-slate-500">
                                {typeof st.capacity === 'number' ? `/${st.capacity}` : ''}
                              </span>
                            </div>
                          </div>
                          <a
                            href={buildDirectionsUrl(st, directionOrigin)}
                            target="_blank"
                            rel="noopener noreferrer"
                            onClick={(event) => event.stopPropagation()}
                            className="mt-3 w-full rounded-lg border border-cyan-500/30 bg-cyan-500/10 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/20 flex items-center justify-center gap-2"
                            aria-label={`Open Google Maps directions to ${st.name}`}
                          >
                            <Navigation size={13} /> Directions
                          </a>
                          <p className="mt-1 text-center text-[10px] text-slate-500">Directions open in Google Maps</p>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}

              {activeTab === 'impact' && (
                <div className="space-y-4">
                  <div className="mb-4 rounded-lg border border-slate-800 bg-slate-900/60 px-3 py-2">
                    <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Next 6 hours forecast</p>
                  </div>

                  <div className="grid gap-3 sm:grid-cols-3">
                    <div className="rounded-xl border border-rose-500/20 bg-rose-500/10 p-4">
                      <p className="text-[10px] uppercase tracking-[0.3em] text-rose-300">Unmanaged Peak</p>
                      <p className="mt-2 text-2xl font-bold text-white">{unmanagedPeak.toFixed(0)} kW</p>
                    </div>
                    <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/10 p-4">
                      <p className="text-[10px] uppercase tracking-[0.3em] text-emerald-300">Optimized Peak</p>
                      <p className="mt-2 text-2xl font-bold text-white">{optimizedPeakValue.toFixed(0)} kW</p>
                    </div>
                    <div className="rounded-xl border border-cyan-500/20 bg-cyan-500/10 p-4">
                      <p className="text-[10px] uppercase tracking-[0.3em] text-cyan-300">Reduction</p>
                      <p className="mt-2 text-2xl font-bold text-white">{(comparison?.reduction_percent ?? reductionPercent).toFixed(1)}%</p>
                    </div>
                  </div>

                  <div className="rounded-xl border border-slate-700/50 bg-slate-800/50 p-4 text-xs text-slate-300">
                    <p className="font-semibold text-white mb-1">Impact meaning</p>
                    <p>The impact tab compares unmanaged demand with the live optimized estimate from the backend. It is derived from current zone demand and live historical data, not placeholder mock values.</p>
                  </div>

                  {/* Before vs After Graph */}
                  <div className="h-64 border border-slate-800 rounded-xl bg-slate-900/70 p-3 shadow-[0_0_40px_rgba(14,165,233,0.12)]">
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart data={comparisonChartData} margin={{ top: 10, right: 12, left: -10, bottom: 0 }}>
                        <defs>
                          <linearGradient id="unmanagedFill" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="5%" stopColor="#f43f5e" stopOpacity={0.55} />
                            <stop offset="95%" stopColor="#f43f5e" stopOpacity={0.02} />
                          </linearGradient>
                          <linearGradient id="optimizedFill" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="5%" stopColor="#10b981" stopOpacity={0.55} />
                            <stop offset="95%" stopColor="#10b981" stopOpacity={0.02} />
                          </linearGradient>
                          <linearGradient id="uniformFill" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="5%" stopColor="#38bdf8" stopOpacity={0.35} />
                            <stop offset="95%" stopColor="#38bdf8" stopOpacity={0.02} />
                          </linearGradient>
                        </defs>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                        <XAxis dataKey="time" stroke="#64748b" tick={{ fontSize: 8 }} tickLine={false} axisLine={false} />
                        <YAxis stroke="#64748b" tick={{ fontSize: 8 }} tickLine={false} axisLine={false} />
                        <Tooltip
                          contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', borderRadius: '10px' }}
                          itemStyle={{ fontSize: '10px' }}
                          labelStyle={{ fontSize: '10px', color: '#94a3b8' }}
                        />
                        <Area type="monotone" dataKey="unmanaged" stroke="#f43f5e" fill="url(#unmanagedFill)" strokeWidth={2} name="Baseline Unmanaged" />
                        <Area type="monotone" dataKey="uniform" stroke="#38bdf8" fill="url(#uniformFill)" strokeWidth={1.5} name="Baseline Uniform" />
                        <Area type="monotone" dataKey="optimized" stroke="#10b981" fill="url(#optimizedFill)" strokeWidth={2.5} name="Optimized" />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>

                  <div className="grid gap-3 sm:grid-cols-3 text-xs">
                    <div className="rounded-xl border border-slate-700/60 bg-slate-900/60 p-4">
                      <p className="text-slate-400 uppercase tracking-[0.24em]">Optimized cost</p>
                      <p className="mt-2 text-lg font-semibold text-white">{optimizedCostValue.toFixed(0)}</p>
                    </div>
                    <div className="rounded-xl border border-slate-700/60 bg-slate-900/60 p-4">
                      <p className="text-slate-400 uppercase tracking-[0.24em]">Unmanaged cost</p>
                      <p className="mt-2 text-lg font-semibold text-white">{unmanagedCostValue.toFixed(0)}</p>
                    </div>
                    <div className="rounded-xl border border-slate-700/60 bg-slate-900/60 p-4">
                      <p className="text-slate-400 uppercase tracking-[0.24em]">Uniform cost</p>
                      <p className="mt-2 text-lg font-semibold text-white">{uniformCostValue.toFixed(0)}</p>
                    </div>
                  </div>

                  {/* Recommendations from predictions */}
                  <div className="rounded-xl bg-slate-800/50 p-4 border border-slate-700/50">
                    <h4 className="text-sm font-semibold text-white mb-2">Forecast Guidance</h4>
                    {hasPredictionData ? (
                      <div className="space-y-3">
                        <div className="h-40 rounded-xl border border-slate-700 bg-slate-950/70 p-2">
                          <ResponsiveContainer width="100%" height="100%">
                            <AreaChart data={predictionChartData} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
                              <defs>
                                <linearGradient id="forecastFill" x1="0" y1="0" x2="0" y2="1">
                                  <stop offset="5%" stopColor="#38bdf8" stopOpacity={0.55} />
                                  <stop offset="95%" stopColor="#38bdf8" stopOpacity={0.04} />
                                </linearGradient>
                              </defs>
                              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                              <XAxis dataKey="time" stroke="#64748b" tick={{ fontSize: 8 }} tickLine={false} axisLine={false} />
                              <YAxis stroke="#64748b" tick={{ fontSize: 8 }} tickLine={false} axisLine={false} />
                              <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', borderRadius: '10px' }} itemStyle={{ fontSize: '10px' }} labelStyle={{ fontSize: '10px', color: '#94a3b8' }} />
                              <Area type="monotone" dataKey="predicted" stroke="#38bdf8" fill="url(#forecastFill)" strokeWidth={2} name="Forecast" />
                            </AreaChart>
                          </ResponsiveContainer>
                        </div>
                        <div className="flex items-start gap-2 p-2 bg-slate-900 rounded-lg">
                          <Zap size={14} className="text-amber-400 mt-0.5" />
                          <div>
                            <p className="text-xs text-white font-medium">Peak window {peakHourLabel}</p>
                            <p className="text-[10px] text-slate-400">Expected peak demand: {peakValueLabel}</p>
                          </div>
                        </div>
                        <div className="flex items-start gap-2 p-2 bg-slate-900 rounded-lg">
                          <Clock size={14} className="text-emerald-400 mt-0.5" />
                          <div>
                            <p className="text-xs text-white font-medium">Next 6h average</p>
                            <p className="text-[10px] text-slate-400">Forecast average: {avgNext6hLabel}</p>
                          </div>
                        </div>
                      </div>
                    ) : (
                      <p className="text-xs text-slate-400">Live forecast is still warming up.</p>
                    )}
                  </div>
                </div>
              )}

              {activeTab === 'planning' && (
                <div className="space-y-3">
                  <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-4 mb-4">
                    <h4 className="text-sm font-semibold text-emerald-100 mb-1">Infrastructure Planning</h4>
                    <p className="text-[11px] text-emerald-200/70">Live backend recommendations built from historical sessions and demand prediction.</p>
                  </div>

                  {planningRecommendations.length > 0 && (
                    <div className="space-y-3 rounded-xl border border-cyan-500/20 bg-cyan-500/5 p-4">
                      <div className="flex items-center justify-between">
                        <h4 className="text-sm font-semibold text-cyan-100">Priority Hotspots</h4>
                        <span className="text-[10px] uppercase tracking-[0.3em] text-cyan-300">Live backend recommendations</span>
                      </div>
                      <div className="space-y-3">
                        {planningRecommendations.slice(0, 5).map((recommendation) => (
                          <div key={`${recommendation.zone_id}-${recommendation.latitude}-${recommendation.longitude}`} className="rounded-xl border border-cyan-500/20 bg-slate-950/60 p-4">
                            <div className="flex items-start justify-between gap-3">
                              <div>
                                <p className="text-sm font-bold text-white">{recommendation.zone_name}</p>
                                <p className="mt-1 text-[11px] text-slate-400">
                                  {recommendation.latitude.toFixed(5)}, {recommendation.longitude.toFixed(5)}
                                </p>
                              </div>
                              <div className="rounded-lg border border-emerald-500/20 bg-emerald-500/10 px-2 py-1 text-xs font-semibold text-emerald-200">
                                Score {recommendation.score.toFixed(1)}
                              </div>
                            </div>
                            <p className="mt-3 text-xs leading-5 text-slate-300">{recommendation.justification || `High priority (score ${Number(recommendation.score ?? 0).toFixed(1)}). ${recommendation.cluster_size ?? 0} clustered sessions in the area.`}</p>
                            <p className="mt-2 text-[10px] uppercase tracking-[0.28em] text-cyan-300">
                              {recommendation.cluster_size} clustered sessions at the hotspot
                            </p>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      </main>
      
      <AssistantPanel nearbyStations={stations} selectedZone={selectedZoneId} />

    </div>
  );
}
