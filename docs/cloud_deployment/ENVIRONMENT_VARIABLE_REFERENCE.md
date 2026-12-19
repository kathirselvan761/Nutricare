# NutriCare AI — Environment Variable Reference

Every variable name below is verified directly from source code (`os.getenv(...)`). Set all secrets only in Render Dashboard (`sync: false`). Never commit secret values.

## 1. `nutricare-main-backend` (`backend/`)
| Variable | Required | Default / Example | Source File |
|---|---|---|---|
| `DATABASE_URL` | Yes | From `nutricare-postgres-staging` (`postgres://`/`postgresql://` auto-normalized to `postgresql+psycopg://`) | `backend/app/database.py` |
| `DB_SSLMODE` | No | `"require"` (auto-enforced for non-localhost) | `backend/app/database.py` |
| `ALLOWED_ORIGINS` | Yes | `https://nutricare-main-backend.onrender.com` | `backend/app/main.py` |
| `CHATBOT_SERVICE_URL` | Yes | `https://<chatbot-service>.onrender.com` | `backend/app/routers/chatbot_proxy.py` |
| `CHATBOT_SERVICE_KEY` | Yes | Shared 32+ char secret matching `NUTRICARE_BACKEND_SERVICE_KEY` | `backend/app/routers/chatbot_proxy.py` |
| `ML_SERVICE_URL` | Yes | `https://<ml-staging-service>.onrender.com` | `backend/app/routers/ml_proxy.py` |
| `ML_RESEARCH_API_KEY` | Conditional | Shared 32+ char secret matching `RESEARCH_API_KEY` | `backend/app/routers/ml_proxy.py` |
| `ML_RECOMMENDATION_API_KEY` | Conditional | Shared 32+ char secret matching `RECOMMENDATION_API_KEY` | `backend/app/routers/ml_proxy.py` |
| `ALLOW_SYNTHETIC_ML_RESEARCH_PROXY` | No | `"false"` (safe default) | `backend/app/routers/ml_proxy.py` |

## 2. `nutricare-ai-chatbot-bm25` (`chatbot_service/`)
| Variable | Required | Default / Example | Source File |
|---|---|---|---|
| `GEMINI_API_KEY` | Yes | Set in Render Dashboard only (checked at import time) | `chatbot/config.py` |
| `GEMINI_MODEL` | No | `"gemini-3.1-flash-lite"` | `render.yaml` |
| `RAG_RETRIEVAL_MODE` | No | `"bm25_lightweight"` | `render.yaml` |
| `CHATBOT_USER_AUTH_REQUIRED` | No | `"true"` | `chatbot/security/auth.py` |
| `CHATBOT_JWT_SECRET` | Yes | 32+ char random secret | `chatbot/security/auth.py` |
| `NUTRICARE_BACKEND_SERVICE_KEY` | Yes | Shared 32+ char secret matching `CHATBOT_SERVICE_KEY` | `chatbot/security/auth.py` |
| `ML_API_BASE_URL` | Yes | `https://<ml-staging-service>.onrender.com` | `render.yaml` |
| `ML_API_TIMEOUT` | No | `"60"` | `render.yaml` |
| `CHATBOT_RESEARCH_ENABLED` | No | `"false"` | `render.yaml` |
| `ML_RESEARCH_ENABLED` | No | `"false"` | `render.yaml` |
| `CHATBOT_DB_PATH` | No | `"/tmp/nutricare_chatbot.sqlite3"` | `chatbot/sessions/session_store.py` |
| `ALLOWED_ORIGINS` | No | `https://nutricare-main-backend.onrender.com` | `main.py` |

## 3. `nutricare-ml-recommendation-staging` (`ml_service/deployment/`)
| Variable | Required | Default / Example | Source File |
|---|---|---|---|
| `ENABLE_RESEARCH_PREDICTIONS` | No | `"false"` | `deployment/main.py` |
| `ENABLE_RECOMMENDATION_RESEARCH` | No | `"false"` | `deployment/main.py` |
| `RESEARCH_API_KEY` | Conditional | 32+ char random secret | `deployment/main.py` |
| `RECOMMENDATION_API_KEY` | Conditional | 32+ char random secret | `deployment/main.py` |
| `ALLOWED_ORIGINS` | No | `https://nutricare-main-backend.onrender.com` | `deployment/main.py` |
