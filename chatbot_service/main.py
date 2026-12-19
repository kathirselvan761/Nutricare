"""
NutriCare AI Chatbot - Unified FastAPI Application Entrypoint (STEP 23).

Preserves all existing general & personalized routes alongside persistent sessions,
daily meal planning, feedback, monitoring, and fail-closed research RAG endpoints.
"""

from __future__ import annotations

import os
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from chatbot.feedback.feedback_routes import router as feedback_router
from chatbot.monitoring.metrics import get_metrics_registry
from chatbot.monitoring.monitoring_routes import router as monitoring_router
from chatbot.nutrition.meal_routes import router as meal_router
from chatbot.personalized_routes import router as personalized_router
from chatbot.rag.rag_routes import router as rag_router
from chatbot.routes import router as chatbot_router
from chatbot.sessions.session_routes import router as session_router
from chatbot.unified_integration.unified_routes import router as unified_router


def _parse_allowed_origins() -> list[str]:
    raw = os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:3000,http://localhost:8080,http://127.0.0.1:8000",
    )
    origins = [o.strip() for o in raw.split(",") if o.strip() and o.strip() != "*"]
    return origins or ["http://localhost:3000"]


app = FastAPI(
    title="NutriCare AI Chatbot API",
    version="1.0.0",
    description="Medical education and nutrition guidance chatbot for NutriCare AI.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_parse_allowed_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Research-Token", "X-Service-Key", "X-User-Id"],
)


@app.middleware("http")
async def security_and_telemetry_middleware(request: Request, call_next):
    t0 = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Cache-Control", "no-store")
    get_metrics_registry().record_http_request(
        path=request.url.path,
        status_code=response.status_code,
        latency_ms=elapsed_ms,
    )
    return response


@app.get("/")
def root():
    return {
        "service": "NutriCare AI Chatbot",
        "status": "running",
        "version": "1.0.0",
        "documentation": "/docs",
    }


app.include_router(chatbot_router, prefix="/api/v1/chatbot")
app.include_router(personalized_router, prefix="/api/v1/chatbot")
app.include_router(meal_router, prefix="/api/v1/chatbot")
app.include_router(session_router, prefix="/api/v1/chatbot")
app.include_router(feedback_router, prefix="/api/v1/chatbot")
app.include_router(monitoring_router, prefix="/api/v1/chatbot")
app.include_router(rag_router, prefix="/api/v1/chatbot")
app.include_router(unified_router, prefix="/api/v1/chatbot")
