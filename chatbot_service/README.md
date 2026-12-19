# NutriCare AI Chatbot — Research & Educational Prototype

> **Clinical Safety Notice:** This system is an **educational & research prototype** (`clinical_use_allowed=False`, `patient_facing_rag_allowed=False`, `live_ml_predictions_allowed=False`). It does not diagnose medical conditions, prescribe medication dosages, or replace licensed clinicians.

## Overview
NutriCare AI Chatbot is a multilingual (**English / Tamil / Tanglish**), FastAPI-based educational health and nutrition assistant supporting the NutriCare ecosystem:
- **Verified Safety & Emergency Firewall (`chatbot/safety.py`, `chatbot/safety_engine.py`):** Instant pre-LLM red-flag escalation (cardiac chest pain, breathing difficulty, stroke signs, anaphylaxis, self-harm crisis in English, Tamil, and Tanglish) + post-generation prescribing/diagnosis blocking.
- **Hybrid RAG Pipeline (`chatbot/rag/`):** Complete governance-driven medical RAG pipeline over **331** L2-normalized candidate vectors (`384-d` `paraphrase-multilingual-MiniLM-L12-v2`, `IndexFlatIP` FAISS + JSON-only Lucene-IDF BM25, RRF fusion, EN/TA/Tanglish deterministic glossing, citation & injection validation). Fail-closed `mode="production"` returns 0 hits while `eligible_documents == 0`.
- **Multilingual NLU & Intent Routing (`chatbot/intents/`, `chatbot/multilingual/`):** 28 confidence-scored intents covering NCDs, BMI, medication education, allergies, Tamil Nadu & Indian nutrition, and safe deterministic refusals.
- **NCD Education, Tamil Nadu Food Catalog & Daily Meal Planner (`chatbot/nutrition/`):** Curated NCD education + regional dietary suggestions (idli, ragi dosai, kambu koozh, thinai pongal, murungai keerai, sundal, neer mor) explicitly tagged `PROVISIONAL_EDUCATIONAL_REFERENCE_PENDING_IFCT` alongside seasonal guidance and strict allergy/lactose/gluten/CKD conflict filters.
- **Research-Only ML Contracts (`chatbot/ml_*.py`):** Exact validated 3-model contracts (`28` food + `8` compliance + `14` health trend = `50` features) in strict offline `RESEARCH_ONLY` mode.
- **Authenticated Sessions, Feedback, Monitoring & Integrations (`chatbot/sessions/`, `chatbot/feedback/`, `chatbot/monitoring/`, `integrations/`, `migrations/`):** Owner-isolated SQLite persistence matching PostgreSQL migrations, HMAC/session-hash Bearer + `X-Service-Key` auth, feedback APIs, anonymized metrics, main backend async bridge, and Jetpack Compose Android starter package.

## Quick Start (Local Windows / Linux)
```powershell
# Verify Python 3.12 virtual environment
.\.venv312\Scripts\python.exe --version
.\.venv312\Scripts\python.exe -m pip check

# Run complete automated regression suite (2,219 tests verified)
.\.venv312\Scripts\python.exe -m pytest tests/ -q --strict-markers --strict-config

# Start local FastAPI server cleanly
.\.venv312\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

## Key Endpoints (`/api/v1/chatbot`)
- `GET /` — Service summary
- `GET /api/v1/chatbot/health` & `GET /api/v1/chatbot/ready` — Health & dependency readiness
- `POST /api/v1/chatbot/chat` — General educational chat with emergency bypass
- `POST /api/v1/chatbot/personalized` — Synthetic patient-context educational guidance
- `POST /api/v1/chatbot/meal-plan` — Allergy-safe daily South Indian educational meal planner
- `POST/GET/DELETE /api/v1/chatbot/sessions*` — Authenticated owner-isolated conversation history
- `POST /api/v1/chatbot/feedback` — Non-PII user feedback (`GET /feedback/summary` protected)
- `GET /api/v1/chatbot/metrics` — Protected anonymized telemetry
- `GET/POST /api/v1/chatbot/research/rag/*` — Disabled by default; requires `CHATBOT_RESEARCH_ENABLED=true` & `>=32`-char `X-Research-Token`

## Key Documentation & Audits
- [Full Technical Architecture & Operations Guide](docs/PROJECT_DOCUMENTATION.md)
- [Development Progress Tracker](docs/DEVELOPMENT_PROGRESS.md)
- [STEP 12.12 Retrieval Evaluation Report](reports/rag_audit/retrieval_eval_report.md)
- [STEP 29 Performance & RAM Benchmarks](reports/rag_audit/performance_benchmarks.json)
- [STEP 33 Source Licensing & Clinical Review Audit](reports/rag_audit/licensing_and_clinical_review_audit.md)
- [STEP 34 Security & Repository Audit](reports/SECURITY_AND_REPOSITORY_AUDIT.md)
- [Final Project Completion Report](reports/FINAL_PROJECT_COMPLETION_REPORT.md)
