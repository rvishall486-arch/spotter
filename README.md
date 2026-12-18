# Weather-Aware Truck Routing System (RouteShield Freight)

A production-quality full-stack logistics application built with **React + TypeScript + Tailwind CSS + Leaflet + Recharts** on the frontend and **Python + Django + Django REST Framework** on the backend. It helps truck drivers and dispatch teams identify the safest freight corridor by combining multi-route generation, ETA-aligned hourly weather forecasts, heavy-load wind rules, interactive corridor heatmaps, and deterministic safety-first route recommendations.

---

## Key Features

- **3-Route Corridor Generation**: Generates 3 alternative routes via **OpenRouteService** (HGV truck routing when `ORS_API_KEY` is configured) or **OpenStreetMap OSRM** (live road network fallback with perpendicular bypass detours), plus a clearly badged **Demo Mode** when offline or when sample data is requested.
- **ETA-Aligned Weather Checkpoints**: Samples route checkpoints every **10**, **25**, or **50 miles**, computes the truck's estimated arrival time at each checkpoint from cumulative distance and travel time, and matches hourly forecast data from **OpenWeatherMap** or **Open-Meteo** (no current-weather substitution or fabricated forecasts).
- **Exact Weather & Truck-Load Risk Engine**:
  - **Wind Speed (mph)**: Low `<25`, Moderate `25–34`, High `35–44`, Severe `45–54`, No Travel `>=55`
  - **Rainfall (in/hr)**: Low `<0.10`, Moderate `0.10–0.25`, High `0.25–0.50`, Severe `0.50–1.00`, No Travel `>1.00`
  - **Snowfall (in/hr)**: Low `<0.5`, Moderate `0.5–1.0`, High `1.0–2.0`, Severe `2.0–3.0`, No Travel `>3.0`
  - **Load-Specific Rules**:
    1. Wind `>= 55 mph` → **NO TRAVEL** for any load
    2. Wind `45–54 mph` + load `> 30,000 lb` → **NO TRAVEL**
    3. Wind `35–44 mph` + load `> 40,000 lb` → **SEVERE**
- **Deterministic Route Recommendation Algorithm**:
  - Excludes routes containing `NO_TRAVEL` checkpoints (displays explicit warning if all 3 routes are unsafe).
  - Ranks eligible routes lexicographically by:
    1. Fewest **SEVERE** miles
    2. Fewest **HIGH** miles
    3. Lowest average weather risk score
    4. Shortest estimated travel time
- **Interactive Map & 0–48h Weather Heatmap**:
  - Distinct route polylines, origin/destination markers, risk-colored checkpoint pins with detailed popups, layer/route toggles, zoom/reset/fullscreen controls.
  - Corridor weather heatmap synchronized with route selection and a **0–48 hour forecast slider** (with Play/Pause sweep).
- **Analytics & Route History**:
  - Fleet Dashboard KPIs, checkpoint risk distribution charts, detailed route analytics (pie, intensity line, distance & travel time bar charts), and paginated route history persisted in SQLite/PostgreSQL.

---

## Project Structure

```text
├── .env.example
├── .gitignore
├── render.yaml           # Render Blueprint (deploys backend/ + PostgreSQL)
├── README.md
├── backend/
│   ├── .env.example      # Backend-only environment variables (Render / local)
│   ├── build.sh          # Render build script (install, collectstatic, migrate)
│   ├── Procfile          # Gunicorn web process entrypoint
│   ├── config/           # Django settings, URLs, WSGI/ASGI
│   ├── routes/           # Models, DRF serializers, API views, migrations
│   ├── weather/          # Weather app module
│   ├── risk/             # Risk app module
│   ├── services/         # Business logic decoupled from views
│   │   ├── geocoding_service.py
│   │   ├── routing_service.py
│   │   ├── weather_service.py
│   │   ├── checkpoint_service.py
│   │   ├── risk_engine.py
│   │   ├── recommendation_service.py
│   │   └── demo_data.py
│   ├── tests/            # Unit & API integration tests
│   ├── manage.py
│   └── requirements.txt
└── frontend/
    ├── .env.example      # Frontend-only environment variables (Vercel / local)
    ├── vercel.json       # Vercel Vite build + SPA routing config
    ├── src/
    │   ├── components/   # Map, Heatmap Slider, Autocomplete, Cards, Table
    │   ├── layouts/      # Responsive Sidebar Dashboard Layout
    │   ├── pages/        # Dashboard, Route Planner, Route Details, History
    │   ├── services/     # Axios API client & error extractor
    │   ├── hooks/        # Debounce hook
    │   ├── types/        # TypeScript domain types
    │   └── utils/        # Risk colors, labels, formatters
    ├── package.json
    ├── tailwind.config.js
    └── vite.config.ts
```

---

## Local Setup & Installation

### 1. Environment Variables
Copy `.env.example` to `.env` in the repository root:
```bash
cp .env.example .env
```
- **API Keys (Optional for live OSM + Open-Meteo; recommended for production)**:
  - `ORS_API_KEY` — OpenRouteService key for HGV truck routing (falls back to OSRM if unset)
  - `OPENWEATHER_API_KEY` — OpenWeatherMap key (falls back to Open-Meteo hourly forecast if unset)
  - `DEMO_MODE=False` — Set `True` to force sample demo mode globally

### 2. Backend Setup (Django + DRF)
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 8000
```

#### PostgreSQL Configuration (Optional / Production)
Set `DATABASE_URL=postgresql://user:password@localhost:5432/truck_routing` or `DB_ENGINE=postgresql` with `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` in `.env`, then run `python manage.py migrate`.

### 3. Frontend Setup (React + Vite + TypeScript)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

---

## REST API Documentation

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/health/` | Health check for backend, database, and configured providers |
| `GET` | `/api/geocode/?q=...` | Location autocomplete suggestions (Nominatim or Demo catalog) |
| `POST` | `/api/routes/analyze/` | Generates 3 routes, samples checkpoints, fetches ETA weather, computes risk & recommendation, persists to DB |
| `POST` | `/api/routes/weather/` | Returns 0–48h corridor weather heatmap frames for a `route_option_id` or coordinate list |
| `GET` | `/api/routes/history/` | Paginated list of saved route searches |
| `GET` | `/api/routes/stats/` | Aggregated fleet KPIs, risk distribution, and weather summary |
| `GET` | `/api/routes/<id>/` | Complete route search details, route options, and checkpoints |
| `DELETE` | `/api/routes/<id>/` | Deletes a saved route search |

---

## Running Tests

### Backend Tests (22 tests covering risk boundaries, load rules, checkpoints, recommendation, and API)
```bash
cd backend
python manage.py test tests -v 2
```

### Frontend Type Check & Production Build
```bash
cd frontend
npm run lint
npm run build
```

---

## Deployment Instructions (Separate Render Backend & Vercel Frontend)

1. **Backend on Render (`backend/` + `render.yaml`)**:
   - Deploy using the root [render.yaml](render.yaml) Blueprint, or create a Python **Web Service** with **Root Directory** set to `backend`:
     - **Build Command:** `bash build.sh` (installs `requirements.txt`, runs `collectstatic --no-input`, runs `migrate --no-input`)
     - **Start Command:** `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 3 --timeout 120` (also defined in `backend/Procfile`)
     - **Health Check Path:** `/api/health/`
   - Configure environment variables (see `backend/.env.example`):
     - `DJANGO_DEBUG=False`, `DJANGO_SECRET_KEY`, `DATABASE_URL` (Render PostgreSQL)
     - `CORS_ALLOWED_ORIGINS=https://your-frontend.vercel.app`
     - Optional: `CORS_ALLOWED_ORIGIN_REGEXES=^https://.*\.vercel\.app$` for Vercel preview URLs
     - Optional API keys: `ORS_API_KEY`, `OPENWEATHER_API_KEY`
2. **Frontend on Vercel (`frontend/` + `frontend/vercel.json`)**:
   - Create a Vercel project with **Root Directory** set to `frontend` (uses `frontend/vercel.json` for Vite build and SPA rewrites).
   - Set environment variable in Vercel (see `frontend/.env.example`):
     - `VITE_API_BASE_URL=https://your-render-backend.onrender.com/api`
