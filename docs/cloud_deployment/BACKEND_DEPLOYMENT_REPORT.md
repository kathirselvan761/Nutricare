# NutriCare AI — Main FastAPI Backend Deployment Report

## Status
- **Cloud Deployment Status**: `READY_NOT_YET_DEPLOYED` (awaiting GitHub push permission & Render Blueprint apply).
- **Service Name**: `nutricare-main-backend`
- **Root Directory**: `backend`
- **Runtime**: Python `3.11.9`
- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT` (no `--reload`)
- **Health Check Path**: `/health` (executes `SELECT 1` against PostgreSQL)

## Local Verification (Post-Cloud-Prep Edit)
- **Pytest Suite**: `81 passed, 0 failed` (`backend/venv/Scripts/python.exe -m pytest -q`)
- **Env Vars Verified from Source Code**:
  - `DATABASE_URL`, `DB_SSLMODE` (from `database.py`)
  - `ALLOWED_ORIGINS` (from `main.py`)
  - `CHATBOT_SERVICE_URL`, `CHATBOT_SERVICE_KEY` (from `chatbot_proxy.py`)
  - `ML_SERVICE_URL`, `ML_RESEARCH_API_KEY`, `ML_RECOMMENDATION_API_KEY`, `ALLOW_SYNTHETIC_ML_RESEARCH_PROXY` (from `ml_proxy.py`)

## Notes
- `render.yaml` sets `ALLOW_SYNTHETIC_ML_RESEARCH_PROXY = "false"` by default.
- Complete backend deployment template is updated in `backend/.env.production.example` and root `render.yaml`.
