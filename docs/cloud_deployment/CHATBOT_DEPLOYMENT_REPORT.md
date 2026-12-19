# NutriCare AI — AI Chatbot Deployment Report

## Status
- **Cloud Deployment Status**: `READY_NOT_YET_DEPLOYED` (awaiting GitHub push permission & Render Blueprint apply).
- **Service Name**: `nutricare-ai-chatbot-bm25`
- **Root Directory**: `chatbot_service` (packaged size: **`11.95 MB`**)
- **Runtime**: Python `3.12.0`
- **Retrieval Mode**: `RAG_RETRIEVAL_MODE=bm25_lightweight` (neural SentenceTransformer + FAISS disabled for Free Tier `<= 512 MB RAM`)
- **Build Command**: `pip install -r requirements-cloud-bm25.txt` (excludes `torch`, `sentence-transformers`, `transformers`, `faiss-cpu`, `pymupdf`)
- **Start Command**: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- **Health Check Path**: `/api/v1/chatbot/ready`

## Verification Performed
- Verified zero `.env`, `.sqlite*`, `.db`, or `.safetensors` files exist inside `chatbot_service/`.
- Smoke-tested module import with `RAG_RETRIEVAL_MODE=bm25_lightweight` (`CHATBOT_STAGING_IMPORT_OK NutriCare AI Chatbot API 13`).
- Verified `CHATBOT_USER_AUTH_REQUIRED=true`, `CHATBOT_RESEARCH_ENABLED=false`, and `ML_RESEARCH_ENABLED=false` defaults in `render.yaml`.
- Note: `GEMINI_API_KEY` is checked at import time (`chatbot/config.py`) — must be set in Render Dashboard environment variables before startup.
- Patient-facing RAG remains **disabled** (`patient_facing_rag_allowed = false`, `0` clinically approved production documents).
