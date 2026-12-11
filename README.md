# HazardSense — AI-Powered Industrial Safety Monitoring

Real-time computer-vision safety monitoring for industrial workspaces:
missing PPE, restricted-zone intrusion, falls, fire/smoke detection,
incident management, live alerts, audits, and safety analytics.

- **Frontend:** React 19 + TypeScript + Vite + Tailwind (existing SPA, preserved)
- **Backend:** Python 3.12+ / FastAPI / SQLAlchemy 2.0 / Alembic / JWT+RBAC
- **Database:** PostgreSQL (dev default: SQLite)
- **AI:** Pluggable detector interface (YOLO-family); OpenCV video pipeline
- **Realtime:** FastAPI WebSockets for alert/incident/camera events

## Repository layout

```
src/                  React frontend (pages under src/components)
backend/              FastAPI application
  app/api/v1/         REST + WebSocket endpoints
  app/models/         SQLAlchemy models
  app/services/       Auth, rule engine, analytics, storage, seed
  app/ai/             Detector interface + inference pipeline
  migrations/         Alembic migrations
  tests/              pytest suite
docker-compose.yml    Postgres + API
```

## Quick start — full stack

**Prerequisites:** Node.js 20+, Python 3.12+.

```bash
# 1. Backend
cd backend
python -m venv .venv
.venv/Scripts/activate          # Windows (use .venv/bin/activate elsewhere)
pip install -r requirements.txt
cp .env.example .env            # SQLite dev defaults are fine
python -m uvicorn app.main:app --port 8000
# API: http://localhost:8000  ·  Docs: http://localhost:8000/docs

# 2. Frontend (new terminal)
cd ..
npm install
echo VITE_API_URL=http://localhost:8000 > .env.local
npm run dev                     # http://localhost:3000
```

The frontend auto-detects the backend via `VITE_API_URL`. Without it the app
runs in demo mode (localStorage, bundled sample data) — useful for UI work.

### Docker (Postgres + API)

```bash
docker compose up --build       # API :8000, Postgres :5432
```

Set `SECRET_KEY`, `SEED_ADMIN_PASSWORD`, `AI_MODEL_PATH` in `.env` first.

## Development accounts (seeded, dev only)

Password for all: `HazardSense2026!`

| Email | Role |
|---|---|
| admin@hazardsense.io | System Administrator |
| manager@hazardsense.io | Safety Manager |
| supervisor@hazardsense.io | Supervisor / Safety Officer |
| executive@hazardsense.io | Executive / Site Manager |
| auditor@hazardsense.io | Auditor (read-only) |
| ai@hazardsense.io | AI / ML Engineer |

## AI model setup

No trained weights ship with the repo. To enable real detection:

```bash
# backend/.env
AI_MODEL_PATH=/path/to/weights.pt
AI_MODEL_TYPE=yolo
AI_CONFIDENCE_THRESHOLD=0.5
```

Until then, uploads are stored and probed (duration/frames via OpenCV) but
report status `model_not_configured` — no fake detections are generated.
See `INTEGRATION_STATUS.md` for the detector interface contract.

## Testing

```bash
cd backend && pytest          # 35 backend tests
cd .. && npm test             # frontend vitest
npm run lint                  # tsc --noEmit
```

## Documentation

- `BACKEND_IMPLEMENTATION_PLAN.md` — architecture & phased plan
- `API_ENDPOINTS.md` — full REST/WS reference
- `DATABASE_SCHEMA.md` — entity/relationship reference
- `INTEGRATION_STATUS.md` — what is wired, what is pending, limitations
- `backend/.env.example` — backend configuration reference
