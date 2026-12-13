from typing import Any

from fastapi import APIRouter

from app.services import (
    fetch_ai_combined_status,
    fetch_ai_health,
    fetch_ai_models,
    fetch_ai_safety,
)

router = APIRouter(
    prefix="/api/ai",
    tags=["AI Status"],
)


@router.get(
    "/health",
    summary="Get ML Server Health",
    description="Queries the deployed NutriCare AI ML server's `/health` endpoint and returns its liveness and model count status without crashing if unavailable.",
)
async def get_ai_health() -> dict[str, Any]:
    return await fetch_ai_health()


@router.get(
    "/models",
    summary="Get Loaded ML Models",
    description="Queries the deployed NutriCare AI ML server's `/models` endpoint and returns metadata and loading status for each model (e.g. food_recommendation, dietary_compliance, health_trend).",
)
async def get_ai_models() -> dict[str, Any]:
    return await fetch_ai_models()


@router.get(
    "/safety",
    summary="Get ML Safety & Clinical Deployment Status",
    description="Queries the deployed NutriCare AI ML server's `/safety` endpoint and returns research-only mode, clinical deployment approval flags, and safety disclaimers.",
)
async def get_ai_safety() -> dict[str, Any]:
    return await fetch_ai_safety()


@router.get(
    "/status",
    summary="Get Combined AI System Status",
    description="Concurrently queries `/health`, `/models`, and `/safety` on the deployed NutriCare AI ML server and returns a unified status summary (`available`, `degraded`, or `unavailable`).",
)
async def get_ai_status() -> dict[str, Any]:
    return await fetch_ai_combined_status()
