"""
NutriCare AI - STEP 28 Readiness Probe & Protected Metrics Routes.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from chatbot.config import GEMINI_API_KEY, GEMINI_MODEL
from chatbot.monitoring.metrics import get_metrics_registry
from chatbot.rag.source_config import SourceRegistryConfig
from chatbot.rag.source_registry import MedicalSourceRegistry
from chatbot.security.auth import require_service_or_admin
from chatbot.sessions.session_routes import get_session_store
from chatbot.sessions.session_store import SqliteChatSessionStore


router = APIRouter(tags=["Chatbot Monitoring & Readiness"])


@router.get("/ready")
def readiness_check(
    store: SqliteChatSessionStore = Depends(get_session_store),
) -> dict:
    """Non-blocking readiness check validating DB, source governance, and safety locks."""
    db_ok = False
    try:
        db_ok = store.health_check()
    except Exception:
        db_ok = False

    reg_ok = False
    eligible_docs = 0
    try:
        reg = MedicalSourceRegistry.load(SourceRegistryConfig())
        reg_ok = True
        eligible_docs = len(reg.list_eligible_documents())
    except Exception:
        reg_ok = False

    ready = bool(GEMINI_API_KEY) and db_ok and reg_ok
    return {
        "status": "ready" if ready else "degraded",
        "gemini_configured": bool(GEMINI_API_KEY),
        "model": GEMINI_MODEL,
        "session_db_ok": db_ok,
        "source_registry_ok": reg_ok,
        "eligible_rag_documents": eligible_docs,
        "clinical_use_allowed": False,
        "patient_facing_rag_allowed": False,
        "live_ml_predictions_allowed": False,
    }


@router.get("/metrics")
def get_sanitized_metrics(
    _role: str = Depends(require_service_or_admin),
) -> dict:
    """Protected telemetry endpoint (no secrets, no patient text, no PII)."""
    return get_metrics_registry().snapshot()
