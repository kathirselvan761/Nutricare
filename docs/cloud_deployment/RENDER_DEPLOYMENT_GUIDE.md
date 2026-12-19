# NutriCare AI — Render Deployment Guide (Blueprint)

A complete multi-service Render Blueprint is committed at root [`render.yaml`](file:///C:/Users/welcome/AndroidStudioProjects/Nutricare/render.yaml).

## Prerequisites
1. Push `feature/cloud-deployment` to `https://github.com/kathirselvan-42/Nutricare.git` (after authenticating as `kathirselvan-42` or granting collaborator access to `kathirselvan761`).
2. Sign in to [Render Dashboard](https://dashboard.render.com/) and authorize access to `kathirselvan-42/Nutricare`.

## Blueprint Resources (`render.yaml`)
| Resource Name | Type | Root Directory | Plan | Health Check |
|---|---|---|---|---|
| `nutricare-postgres-staging` | PostgreSQL (`nutricare_staging`) | N/A | `free` | Managed |
| `nutricare-main-backend` | Web Service (Python `3.11.9`) | `backend` | `free` | `/health` |
| `nutricare-ai-chatbot-bm25` | Web Service (Python `3.12.0`) | `chatbot_service` | `free` | `/api/v1/chatbot/ready` |
| `nutricare-ml-recommendation-staging` | Web Service (Python `3.11.9`) | `ml_service/deployment` | `free` | `/health` |

## Deployment Sequence
1. In Render Dashboard, select **New + -> Blueprint**, choose `kathirselvan-42/Nutricare`, branch `feature/cloud-deployment`.
2. Provide all `sync: false` secrets in the Render Dashboard (never in Git):
   - Generate 32+ character random secrets for `CHATBOT_SERVICE_KEY` / `NUTRICARE_BACKEND_SERVICE_KEY` (must match identically), `CHATBOT_JWT_SECRET`, `RESEARCH_API_KEY` / `ML_RESEARCH_API_KEY`, and `RECOMMENDATION_API_KEY` / `ML_RECOMMENDATION_API_KEY`.
   - Enter your `GEMINI_API_KEY` on `nutricare-ai-chatbot-bm25` only (never in Android).
3. After all 3 web services finish first deploy, set the real Render HTTPS URLs:
   - `CHATBOT_SERVICE_URL` on `nutricare-main-backend` -> `https://<chatbot-service>.onrender.com`
   - `ML_SERVICE_URL` on `nutricare-main-backend` -> `https://<ml-staging-service>.onrender.com`
   - `ML_API_BASE_URL` on `nutricare-ai-chatbot-bm25` -> `https://<ml-staging-service>.onrender.com`
4. Apply SQL migrations `backend/migrations/001_*.sql`, `002_*.sql`, and `003_end_to_end_tables.sql` against `nutricare-postgres-staging` using `psql` with `sslmode=require`.
5. Keep `clinical_use_allowed = false`, `CHATBOT_RESEARCH_ENABLED = false`, `ML_RESEARCH_ENABLED = false`, `ENABLE_RESEARCH_PREDICTIONS = false`, and `ENABLE_RECOMMENDATION_RESEARCH = false` unless explicitly authorized for synthetic research testing.
