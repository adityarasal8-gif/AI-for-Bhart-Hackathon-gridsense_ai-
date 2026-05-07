# GridSense AI — Codebase Context Summary

> **BESCOM AI-Powered EV Charging Optimization & Infrastructure Planning System**  
> Status: Active Development | Version: 1.0 | Last Updated: April 2026

---

## 1. TECH STACK & ENVIRONMENT

### Frontend Stack
- **Framework**: React 18.2.0 + TypeScript 5.2.2
- **Build Tool**: Vite 5.0.0 (with React plugin)
- **Routing**: React Router DOM 7.14.2
- **Styling**: Tailwind CSS 3.3.5 + Vanilla CSS (design system)
- **UI Components**: Lucide React 0.292.0
- **Charts/Visualization**: Recharts 2.9.0 (primary), D3.js (planned)
- **Maps**: React-Map-GL 8.1.1 + MapLibre-GL 5.24.0
- **Animations**: Framer Motion 12.38.0 + CSS keyframes
- **Authentication**: Firebase 12.12.1 (client-side auth)
- **Utilities**: Clsx 2.0.0 (class merging), Tailwind-merge 2.0.0
- **Deployment**: Vercel (via vercel.json configuration)

### Backend Stack
- **Framework**: FastAPI 0.104.1 (Python async web framework)
- **Server**: Uvicorn 0.24.0 (ASGI)
- **Database**: PostgreSQL (production) / SQLite (development)
- **ORM**: SQLAlchemy 2.0.23
- **Async Driver**: Psycopg2-binary 2.9.9
- **Data Validation**: Pydantic 2.5.0
- **Authentication**: Python-jose 3.3.0 + Passlib 1.7.4 + Bcrypt 4.0.1
- **Machine Learning**: scikit-learn 1.3.2, XGBoost 2.0.2
- **Optimization** (optional): Google OR-Tools 9.15.6755 (moved to requirements-optional.txt)
- **Data Processing**: Pandas 2.1.4
- **Cache**: Redis 5.0.1 (for caching predictions & dashboard data)
- **HTTP Client**: HTTPX 0.25.2
- **Email Validation**: email-validator 2.1.0
- **Multipart Handling**: python-multipart 0.0.6

### DevOps & Deployment
- **Containerization**: Docker + Docker Compose
  - Frontend: Vite SPA (deployed as static site on Vercel)
  - Backend: Python 3.11 slim container
  - Database: PostgreSQL 15 service
  - Cache: Redis 7 Alpine service
- **Environment Variables**: `.env` configuration (API URL, database credentials, secrets)
- **Build Process**: TypeScript compilation + Esbuild minification (frontend), pip + uvicorn (backend)

---

## 2. PROJECT ARCHITECTURE

### High-Level Design

```
┌─────────────────────────────────────────────────────────────────┐
│                       Frontend (React/Vite)                     │
│  Landing Page → Authentication → Dashboard (Authenticated)      │
├─────────────────────────────────────────────────────────────────┤
│  Components: Hero, Navbar, Charts, Maps, Alerts, Forms          │
│  Context: AuthContext (Firebase), SystemStateContext (State)    │
│  Services: API client (HTTPX), Firebase SDK                     │
└──────────────────────────┬──────────────────────────────────────┘
                           │ HTTP/CORS
┌──────────────────────────▼──────────────────────────────────────┐
│                 Backend API (FastAPI/Uvicorn)                   │
│  Routes: auth, demand, optimize, forecast, locations, alerts    │
│  Services: Prediction, Optimization, Simulation, Alerts         │
│  Middleware: CORS, Logging, Explainability, Response Wrapping   │
├─────────────────────────────────────────────────────────────────┤
│  Models: Zone, ChargingStation, ChargingSession, DemandLog, User│
│  Schemas: DemandPrediction, OptimizationResult, etc.            │
│  Database ORM: SQLAlchemy with Pydantic validation              │
└──────────────────────────┬──────────────────────────────────────┘
                           │
        ┌──────────────────┼──────────────────┐
        │                  │                  │
        ▼                  ▼                  ▼
   PostgreSQL          Redis Cache         External Services
   (Prod DB)           (Predictions,       (Firebase Auth)
                        Dashboard)
```

### Directory Structure

**Frontend** (`src/`)
- `components/` — Reusable UI components
  - `layout/` — Navbar, Footer
  - `sections/` — Landing page sections (Hero, Features, HowItWorks, etc.)
  - `ui/` — Low-level UI elements (AssistantPanel, Cursor, etc.)
- `context/` — React Context providers
  - `AuthContext.tsx` — Firebase auth + token management
  - `SystemStateContext.tsx` — Real-time system state subscription
- `pages/` — Route-level pages
  - `Dashboard.tsx` — Main operator dashboard
  - `Login.tsx` — Authentication page
  - `Profile.tsx` — User profile
  - `Settings.tsx` — Configuration page
- `services/` — API & data services
  - `api.ts` — Backend API client
  - `firebase.ts` — Firebase initialization
  - `mockData.ts` — Fallback/demo data
- `system/` — Core business logic
  - `stateEngine.ts` — Central state management + backend subscription

**Backend** (`backend/app/`)
- `models/` — SQLAlchemy ORM models
  - `user.py` — User (admin/operator roles)
  - `zone.py` — Geographic charging zone
  - `charging_station.py` — Individual charging station
  - `charging_session.py` — Session history
  - `demand_log.py` — Historical demand records
- `routes/` — FastAPI endpoint handlers
  - `auth.py` — User registration & login
  - `demand.py` — Demand prediction endpoint
  - `optimize.py` — Charging schedule optimization
  - `forecast.py` — 24-hour demand forecast
  - `locations.py` — New station recommendations
  - `alerts.py` — Real-time alert system
  - `dashboard.py` — Aggregated dashboard data
  - `simulate.py` — Scenario simulation
  - `realtime.py` — Live demand streaming
  - `roi.py` — ROI calculations
  - `impact.py` — Optimization impact metrics
  - Other routes: `stations.py`, `ev_system.py`, `advanced.py`, `system.py`, `demo.py`
- `services/` — Core business logic
  - `demand_predictor.py` — ML demand forecasting
  - `optimization_engine.py` — Charging schedule LP optimization
  - `location_recommender.py` — Zone scoring for new stations
  - `dashboard_service.py` — Multi-service aggregation
  - `alert_system.py` — Real-time alert generation
  - `simulation_engine.py` — Scenario modeling
  - `explainability_engine.py` — Decision explanations
  - `time_series_engine.py` — Time series analysis
  - `system_state.py` — Aggregated system state
  - `roi_engine.py` — ROI impact calculations
- `schemas/` — Pydantic request/response models
  - `ev.py` — EV-specific data structures
  - `user.py` — User authentication schemas
- `utils/` — Utilities
  - `auth.py` — JWT token creation & password hashing
  - `cache.py` — Redis caching wrapper

### Interaction Flow

1. **User Login**: Frontend → Firebase Auth → Backend validates token
2. **Dashboard Load**: Frontend fetches `/dashboard/summary` → SystemState + alerts
3. **Real-time Updates**: Frontend subscribes to `/realtime/{zone_id}` WebSocket-like pattern
4. **Prediction Request**: `/demand/{zone_id}` → DemandPredictor trains on historical data → returns forecast + confidence
5. **Optimization Request**: `/optimize/{zone_id}` → OptimizationEngine (OR-Tools LP) → returns charging schedule
6. **Location Recommendation**: `/locations` → LocationRecommender scores zones → returns top 5

---

## 3. CORE FEATURES & PURPOSE

### Project Mission
**GridSense AI** is a non-invasive AI decision-support overlay for BESCOM's EV charging infrastructure. It predicts demand, optimizes charging schedules, and recommends infrastructure expansion **without modifying existing distribution systems**.

### Implemented Features

#### 🔮 **Demand Forecasting**
- **Algorithm**: Linear Regression (sklearn) with fallback heuristic
- **Input Features**: Hour of day, day of week, weekend flag, historical demand
- **Output**: 24-hour hourly forecast with confidence intervals (±1.96σ)
- **Accuracy Target**: ≤15% MAPE
- **Confidence Tiers**: High (>0.8), Medium (0.6-0.8), Low (<0.6)
- **Cache Duration**: 30 minutes per zone per hour
- **Data Source**: Last 30 days of ChargingSession history

#### ⚡ **Smart Charging Scheduling**
- **Algorithm**: Google OR-Tools Linear Programming (GLOP solver)
- **Objective**: Minimize daily peak load across zone
- **Constraints**:
  - Per-station capacity limits
  - Minimum daily energy delivery (4 hrs × capacity)
  - Hourly peak load upper bounds
- **Output**: Hour-by-hour charging windows with recommended power % for each station
- **Target Reduction**: ≥20% peak load reduction
- **Optimization Scope**: Per-zone granularity

#### 📍 **Infrastructure Planner**
- **Algorithm**: Composite scoring (demand density × growth rate × grid stress)
- **Input Metrics**:
  - Predicted peak-hour demand (kW)
  - Sessions-per-station ratio (growth indicator)
  - Grid utilization (% capacity used at peak)
  - Stress factor: high if utilization >80%
- **Output**: Top 5 zones ranked by infrastructure expansion priority
- **Score Formula**: `demand_density × growth_rate × (1 - grid_stress)`

#### 📊 **Operator Dashboard**
- **Real-Time Display**:
  - Zone-level heatmap (GREEN/YELLOW/RED status)
  - Current system demand & peak load vs. optimized peak
  - Reduction percentage achieved
- **Drill-Down Views**:
  - Individual zone metrics
  - Station load distribution
  - Charging session history
  - Active alerts
- **Export**: PDF reports with timestamp + scenario details

#### 🔔 **Alert System**
- **Alert Types**: 
  - Zone overload (demand > 80% capacity)
  - Equipment degradation
  - Unusual demand patterns
- **Severity Levels**: Low, Medium, High, Critical
- **Routing**: Real-time WebSocket push to dashboard (planned: SMS/email)

#### 🔐 **User Authentication & RBAC**
- **Backend**: JWT tokens (python-jose), bcrypt password hashing
- **Frontend**: Firebase Auth (email/password or OAuth)
- **Roles**: 
  - `admin` — Full access + configuration
  - `operator` — Dashboard + recommendations (no configuration)
- **Token Expiry**: 30 minutes

#### 🎬 **Simulation Engine**
- **Purpose**: Test "what-if" scenarios without live data modification
- **Inputs**: Zone ID, demand multiplier, schedule adjustment
- **Outputs**: Projected demand, peak reduction, alert changes
- **Use Case**: Capacity planning, event preparation, seasonal forecasting

#### 📈 **ROI Calculator**
- **Metrics**: Infrastructure cost vs. operational savings
- **Factors**:
  - Peak demand reduction (kW)
  - Energy cost savings ($/kWh)
  - Infrastructure equipment cost
  - Payback period
- **Scope**: Zone-level or system-wide

---

## 4. CURRENT STATE OF DEVELOPMENT

### Recent Work (April 2026)
- ✅ FastAPI backend restructured with middleware for explainability
- ✅ SQLAlchemy ORM models completed for all entities
- ✅ Demand predictor: Linear Regression model with caching
- ✅ Optimization engine: OR-Tools LP solver integrated
- ✅ Dashboard service: Multi-service aggregator with error handling
- ✅ Frontend: React landing page + authenticated dashboard routes
- ✅ Authentication: JWT backend + Firebase frontend integration
- ✅ Fallback data: Comprehensive local state for offline/demo mode
- ✅ Docker Compose: PostgreSQL + Redis + API containerization

### Functioning Components

| Component | Status | Notes |
|-----------|--------|-------|
| **Authentication (Backend)** | ✅ Complete | JWT, password hashing, role-based access |
| **Authentication (Frontend)** | ✅ Complete | Firebase integration + token storage |
| **Demand Prediction** | ✅ Complete | Linear regression + caching |
| **Optimization Engine** | ✅ Complete | OR-Tools LP solver (optional dep) |
| **Location Recommender** | ✅ Complete | Scoring algorithm implemented |
| **Dashboard Service** | ✅ Complete | Aggregates all services |
| **Real-time Endpoint** | ✅ Complete | Simulation-based fallback |
| **React Router** | ✅ Complete | Landing → Login → Dashboard flow |
| **Context Providers** | ✅ Complete | AuthContext + SystemStateContext |
| **Fallback Data** | ✅ Complete | 15 realistic charging stations (Bengaluru) |
| **Caching** | ✅ Complete | Redis integration (30-min TTL on predictions) |
| **Docker Setup** | ✅ Complete | Full compose file with services |

### Incomplete / Planned Features

| Feature | Status | Reason |
|---------|--------|--------|
| **Advanced ML Models** | 🟡 Partial | Prophet + LSTM not yet integrated (v2.0 roadmap) |
| **WebSocket Real-time Streaming** | ⏳ Planned | Currently polling-based via HTTP |
| **Clustering for Locations** | ⏳ Planned | K-Means + DBSCAN not integrated |
| **PDF Export** | ⏳ Planned | Report generation module pending |
| **Email/SMS Alerts** | ⏳ Planned | Alert notification channels incomplete |
| **Map Visualization** | 🟡 Partial | MapLibre setup present, demo data ready |
| **D3.js Charts** | ⏳ Planned | Using Recharts for now |
| **Mobile Responsiveness** | 🟡 Partial | Tailwind grid layout present, polish needed |
| **Multi-language Support** | ❌ Not Started | English only |
| **Analytics Logging** | 🟡 Partial | Logging present, not yet persisted |

### Data Population Status
- ✅ Hardcoded fallback zones & stations (15 stations across Bengaluru)
- ✅ Seed script (`seed_data.py`) for populating demo database
- ⏳ Live BESCOM data integration (pending API access)
- ⏳ Historical demand logs (>3 months needed for accurate predictions)

---

## 5. KEY INTEGRATIONS & COMPLEX LOGIC

### 5.1 Demand Prediction Pipeline

**Input**: Zone ID + Target DateTime
**Process**:
1. Check Redis cache for existing prediction (key: `demand_{zone_id}_{datetime}`)
2. If cached, return immediately
3. Load last 30 days of ChargingSession history for zone
4. If ≥10 sessions: Train LinearRegression model
   - Features: `[hour_of_day, day_of_week, is_weekend, prev_demand]`
   - StandardScaler normalization
   - Fitted on historical energy_used values
5. If <10 sessions: Use heuristic fallback
   - Base: 30 kW
   - Hour factor: +50% if 6 PM–10 PM (peak hours), else 0%
   - Weekday factor: 1.2× weekdays, 0.8× weekends
6. Calculate confidence intervals: `±1.96 × (demand × (1-confidence) × 0.5)`
7. Assign confidence tier based on model quality
8. Cache result for 1800 seconds
9. Log prediction async to DemandLog table

**Output**: `{demand: float, confidence: float, factors: [str]}`

**Error Handling**: Falls back to heuristic if insufficient data

---

### 5.2 Charging Schedule Optimization

**Input**: Zone ID
**Process**:
1. Query all ChargingStation records for zone
2. If no stations: Return empty recommendation
3. Initialize OR-Tools GLOP solver
4. **Decision Variables**: `station_i_hour_j` ∈ [0, capacity_i] ∀ stations, hours
5. **Objective**: Minimize `peak_load` (max hourly load across all hours)
6. **Constraints**:
   - Hourly total load ≤ peak_load (all time slots)
   - Each station's daily energy ≥ 4 × capacity (prevents zero solution)
   - Solver: GLOP (linear programming)
7. If OPTIMAL status: Extract solution values → generate windows
8. If failed: Return default schedule with 30% confidence
9. **Output**: Per-station charging windows with hour, power (kW), % capacity

**Example Output**:
```json
{
  "recommended_windows": [
    {
      "station_id": 1,
      "windows": [
        {"hour": 0, "power": 32.0, "percentage": 20},
        {"hour": 23, "power": 80.0, "percentage": 50}
      ]
    }
  ],
  "reason": "Optimized to peak load of 450.0 kW",
  "confidence": 0.85
}
```

---

### 5.3 Location Recommendation Scoring

**Algorithm**: Composite multi-factor scoring

For each zone:
1. **Demand Density**: Predicted peak-hour demand ÷ current station count
2. **Growth Rate**: Historical sessions ÷ station count (capped at 10)
3. **Grid Stress**: 
   - Utilization = current_load ÷ total_capacity
   - Stress = max(0, utilization - 0.8) — only stress above 80% threshold
4. **Composite Score**: `demand_density × growth_rate × (1 - grid_stress)`
5. Sort descending, return top 5 zones

**Output**: `[{zone_id, zone_name, score, justification}, ...]`

---

### 5.4 Dashboard Aggregation Service

**Endpoint**: `GET /dashboard/summary`
**Process**:
1. Check cache for pre-computed dashboard (key: `dashboard:summary`)
2. Query all zones from database
3. For each zone:
   - Call SimulationEngine → get realtime demand
   - Aggregate total_demand
   - Track peak_load
4. For each zone:
   - Call OptimizationEngine → compare current vs. optimized
   - Calculate avg reduction %
   - Compute optimized_peak = peak × (1 - avg_reduction/100)
5. Fetch alerts from AlertSystem
6. Fetch recommendations from LocationRecommender
7. Cache aggregated result for 30 seconds
8. **Error Handling**: Catches individual zone errors, continues with others

**Output**:
```json
{
  "total_demand": 5200.0,
  "peak_load": 850.0,
  "optimized_peak": 680.0,
  "reduction_percent": 20.0,
  "high_risk_zones": [3, 15],
  "recommended_zones": [3, 7, 1, 12, 9],
  "realtime_snapshot": [...],
  "timestamp": "2026-04-15T14:30:00"
}
```

---

### 5.5 System State Engine (Frontend)

**File**: `src/system/stateEngine.ts`

**Architecture**:
- Central subscription-based state manager (Observer pattern)
- Single source of truth for UI state
- Fallback to hardcoded demo data if backend unavailable

**Key Functions**:
```typescript
startSystemEngine() // Initializes polling/WebSocket
subscribeSystemState(callback) // Subscribe to state changes
getCurrentState() // Get latest state snapshot
```

**State Structure**:
```typescript
type SystemState = {
  zones: Zone[],           // Geographic charging zones
  stations: Station[],     // Individual charging points
  total_demand: number,    // System-wide demand (kW)
  peak_load: number,       // Current system peak
  optimized_peak: number,  // Optimized target peak
  reduction_percent: number, // Improvement %
  alerts: Alert[],         // Active alerts
  timestamp: string,       // Last update
  current_hour: number,    // For simulation
  scenario: string | null, // Simulation mode
  data_source: 'real' | 'fallback' // Backend status
}
```

**Fallback Data**: 15 realistic Bengaluru charging stations with real operator names (Tata Power, Ather, ChargeZone, etc.)

---

### 5.6 Authentication Flow

**Backend JWT** (`utils/auth.py`):
- Token creation: `create_access_token(data={sub: email}, expires_delta=30 min)`
- Uses `SECRET_KEY` from env
- Algorithm: HS256

**Frontend Firebase**:
- Initialize via `getAuth(app)` with credentials from `.env.local`
- `onAuthStateChanged()` listener for persistent session
- Store token + email in localStorage

**Cross-Boundary**: Frontend Firebase token can be sent to backend; backend can validate via public Firebase keys (optional implementation)

---

### 5.7 Caching Strategy

**Redis Keys**:
- `demand_{zone_id}_{datetime}` → 30 min TTL
- `dashboard:summary` → 30 sec TTL
- Other prediction caches as needed

**Invalidation**: TTL-based auto-expiry; no active invalidation on new data

---

## 6. CURRENT ROADBLOCKS & DEVELOPMENT NOTES

### 6.1 Known Issues & Limitations

| Issue | Impact | Resolution |
|-------|--------|-----------|
| **OR-Tools dependency conflict** | Medium | Moved to `requirements-optional.txt` due to NumPy 2.x incompatibility with scikit-learn 1.3.x. Users need explicit install for optimization. |
| **ML Model Accuracy** | Medium | Current Linear Regression insufficient for production ±15% MAPE target. Prophet + LSTM models on roadmap. |
| **Insufficient Historical Data** | High | Demand predictions unreliable with <30 days data. Bootstrap with real BESCOM logs. |
| **WebSocket Not Implemented** | Low-Medium | Real-time updates currently via HTTP polling. WebSocket streaming for alerts/updates pending. |
| **Firebase Optional** | Low | Frontend gracefully degrades if Firebase config missing (localStorage demo mode). |
| **Hardcoded Fallback Stations** | Low | Demo data only; replace with live BESCOM station registry. |
| **No Multi-language** | Low | English-only deployment. I18n support on roadmap. |

### 6.2 Immediate Next Steps (Recommended)

1. **Populate Real Data**
   - Integrate BESCOM's EV charging station registry
   - Ingest 3+ months of historical charging sessions
   - Validate DemandLog table with real demand patterns

2. **Upgrade ML Models**
   - Implement Prophet (for seasonal decomposition)
   - Add LSTM neural network (for temporal dependencies)
   - Establish ≤15% MAPE validation benchmark

3. **Implement WebSocket Streaming**
   - Use FastAPI WebSockets for real-time alerts
   - Frontend subscription to `/ws/realtime/{zone_id}`
   - Reduce latency from polling intervals

4. **Finalize Alert System**
   - Integrate SMS/email notification providers
   - Implement alert routing rules (admin vs. operator)
   - Add alert history & acknowledgment workflow

5. **Add PDF Export**
   - Use `reportlab` or `pypdf` for report generation
   - Include zone metrics, charts, recommendations
   - Timestamp + user attribution

6. **Production Hardening**
   - Rotate `SECRET_KEY` & database credentials
   - Implement rate limiting (FastAPI `SlowHTTPMiddleware`)
   - Add comprehensive logging + error tracking (Sentry)
   - Enable HTTPS/TLS in production
   - Audit Firebase security rules

### 6.3 Development Workflow Commands

**Backend**:
```bash
# Install dependencies
pip install -r requirements.txt
pip install -r requirements-optional.txt  # For OR-Tools optimization

# Start development server
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# Run database migrations (if using Alembic)
# alembic upgrade head

# Seed demo data
python seed_data.py

# Run tests (tests/ directory to be created)
pytest tests/
```

**Frontend**:
```bash
# Install dependencies
npm install

# Development server with HMR
npm run dev

# Build for production
npm run build

# Preview production build
npm run preview
```

**Docker Compose**:
```bash
# Start all services
docker-compose up -d

# Verify services
python verify_system.py

# Stop all services
docker-compose down
```

### 6.4 Architecture Decision Records (ADRs)

- **FastAPI over Django**: Chosen for async/await support, minimal boilerplate, native Pydantic validation
- **SQLAlchemy ORM**: Preferred over raw SQL for schema flexibility & migration support (Alembic)
- **Linear Regression as baseline**: Acceptable for MVP; will upgrade to Prophet + LSTM in v2.0
- **Redis for caching**: Lightweight, supports TTL auto-expiry, integrates with FastAPI middleware
- **React Context over Redux**: Suitable for current feature set; may refactor to Redux/Zustand if state complexity grows
- **Tailwind CSS**: Utility-first approach reduces custom CSS, enables rapid prototyping

---

## 7. DEPENDENCY MATRIX

### Frontend Dependencies
```
react@18.2.0 (core framework)
├── react-dom@18.2.0 (rendering)
├── react-router-dom@7.14.2 (routing)
├── firebase@12.12.1 (auth)
├── recharts@2.9.0 (charts)
├── react-map-gl@8.1.1 (maps)
│   └── maplibre-gl@5.24.0
├── framer-motion@12.38.0 (animations)
├── lucide-react@0.292.0 (icons)
└── tailwindcss@3.3.5 (styling)
```

### Backend Dependencies (Critical Path)
```
fastapi@0.104.1
├── uvicorn@0.24.0 (server)
├── pydantic@2.5.0 (validation)
├── sqlalchemy@2.0.23 (ORM)
│   └── psycopg2-binary@2.9.9 (PostgreSQL driver)
├── python-jose[cryptography]@3.3.0 (JWT)
├── passlib[bcrypt]@1.7.4 (password hashing)
├── pandas@2.1.4 (data processing)
├── scikit-learn@1.3.2 (ML)
├── xgboost@2.0.2 (gradient boosting)
└── redis@5.0.1 (caching)
```

### Optional Dependencies (Advanced Features)
```
ortools@9.15.6755 (optimization — moved to requirements-optional.txt)
numpy@2.1.0 (numerical computing — required by ortools)
```

---

## 8. DEPLOYMENT ARCHITECTURE

### Development
- Frontend: Vite dev server (localhost:5173)
- Backend: Uvicorn (localhost:8000)
- Database: SQLite or Docker PostgreSQL
- Cache: Docker Redis or local Redis instance

### Production (Vercel + Docker)
- **Frontend**: Vercel (SPA deployment)
  - Static hosting with serverless API routes
  - Automatic HTTPS, CDN edge caching
  - Vercel.json routes SPA requests to index.html
  
- **Backend**: Docker container (AWS ECS, GCP Cloud Run, or self-hosted)
  - PostgreSQL managed database (RDS, Cloud SQL, or external)
  - Redis managed cache (ElastiCache, Redis Cloud, or external)
  - API served at environment-specific domain (e.g., api.gridsense.com)

### Environment Variables
```
# Frontend (.env.local)
VITE_API_URL=https://api.gridsense.com
VITE_FIREBASE_API_KEY=...
VITE_FIREBASE_AUTH_DOMAIN=...
# ... other Firebase config

# Backend (.env)
DATABASE_URL=postgresql://user:pass@host:5432/ev_charging
REDIS_HOST=redis-host
SECRET_KEY=production-secret-key-change-this
```

---

## 9. TESTING & VALIDATION

### Current State
- ✅ Manual API testing via FastAPI `/docs` (Swagger UI)
- ✅ Fallback data ensures frontend renders offline
- ✅ Error handling in dashboard service prevents cascading failures

### Recommended Test Strategy
- **Unit Tests**: Services (demand predictor, optimization engine)
- **Integration Tests**: API routes with mock database
- **E2E Tests**: Landing → Login → Dashboard workflow
- **Load Tests**: Predict API behavior under high concurrency
- **Data Validation**: Check prediction accuracy against real BESCOM logs

---

## 10. SECURITY CONSIDERATIONS

### Authentication & Authorization
- ✅ Passwords hashed with bcrypt (cost factor: default 12)
- ✅ JWT tokens with 30-min expiry
- ✅ Role-based access (admin vs. operator)
- ⚠️ CORS currently permissive (`allow_origins=["*"]`) — restrict in production

### Data Protection
- ⚠️ `SECRET_KEY` hardcoded in examples — use environment variables
- ✅ Pydantic validation prevents injection attacks
- ✅ SQLAlchemy parameterized queries prevent SQL injection
- ⚠️ Email validation via email-validator — check for real deliverability

### Infrastructure
- ⚠️ Docker Compose database password is hardcoded example — randomize in production
- ✅ HTTPS enforced at Vercel edge
- ⏳ Backend HTTPS not yet configured (use reverse proxy/load balancer in production)
- ⏳ Rate limiting not yet implemented

---

## SUMMARY TABLE

| Aspect | Status | Confidence |
|--------|--------|-----------|
| **Core Forecasting** | ✅ | High (baseline model working) |
| **Optimization** | ✅ | Medium (OR-Tools integrated, needs data) |
| **Infrastructure Planning** | ✅ | Medium (algorithm ready) |
| **Dashboard UI** | ✅ | High (landing + auth complete) |
| **Real-time Alerts** | 🟡 | Low (polling only, no notifications) |
| **ML Accuracy** | ⚠️ | Low (insufficient historical data) |
| **Production Deployment** | 🟡 | Medium (Docker ready, config needed) |
| **Data Population** | ⚠️ | Critical blocker |

---

**Document Generated**: April 2026  
**Target Audience**: AI Assistant / Technical Team Lead  
**Intended Use**: Comprehensive onboarding, architecture understanding, roadmap prioritization
