"""
NutriCare AI - STEP 35 FastAPI Routes Exposing Unified Project Integration.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from chatbot.security.auth import AuthenticatedPrincipal, get_current_principal
from chatbot.unified_integration.schemas import (
    FoodActionRequest,
    IntegratedCompleteRequest,
    IntegratedCompleteResponse,
)
from chatbot.unified_integration.unified_service import UnifiedNutriCareService


router = APIRouter(
    prefix="/integrated",
    tags=["Unified NutriCare Integration"],
)

_default_unified_service: UnifiedNutriCareService | None = None


def get_unified_service() -> UnifiedNutriCareService:
    global _default_unified_service
    if _default_unified_service is None:
        _default_unified_service = UnifiedNutriCareService()
    return _default_unified_service


@router.get("/contracts")
def get_integration_contracts(
    service: UnifiedNutriCareService = Depends(get_unified_service),
) -> dict:
    """Inspect ML locks, unified DB status, and non-clinical integration metadata."""
    return {
        "recommendation_engine_available": service.bridge.is_available,
        "unified_database_record_count": len(service.bridge.get_catalogue()) if service.bridge.is_available else 0,
        "ml_and_workflow_status": service.get_ml_and_workflow_status(),
        "doctor_review_workflow": {
            "source_backend_router": "Nutricare/backend/app/routers/doctor.py (admin-approved doctors + assigned patient surveys)",
            "ai_plan_approval_endpoints_present_in_main_backend": False,
            "required_contract": "PENDING_DOCTOR_REVIEW -> APPROVED_BY_DOCTOR before patient release",
        },
        "notification_and_monitoring_workflow": {
            "source_android_screen": "NotificationScreen.kt (currently static sampleNotifications list)",
            "required_contract": "DIETARY_MONITORING_SUMMARY + descriptive adherence metrics (experimental ML unused)",
        },
    }


@router.post("/food-actions")
def evaluate_food_actions_endpoint(
    request: FoodActionRequest,
    _principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: UnifiedNutriCareService = Depends(get_unified_service),
) -> dict:
    """Evaluate retention/modification/reduction/replacement/block actions for logged foods."""
    res = service.bridge.run_complete_pipeline(
        profile_payload=request.profile.model_dump(),
        food_logs=[f.model_dump() for f in request.food_logs],
    )
    return {
        "recommendation_engine_available": res["available"],
        "unified_database_record_count": res["database_record_count"],
        "current_food_analysis": res["current_food_analysis"],
        "food_actions": res["food_actions"],
        "doctor_review_contract": res["doctor_review_contract"],
        "clinical_use_allowed": False,
    }


@router.post("/complete-analysis", response_model=IntegratedCompleteResponse)
def integrated_complete_analysis(
    request: IntegratedCompleteRequest,
    _principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: UnifiedNutriCareService = Depends(get_unified_service),
) -> IntegratedCompleteResponse:
    """End-to-end NutriCare integrated pipeline combining food DB, rules, plans, and chatbot."""
    return service.execute_complete_analysis(request)
