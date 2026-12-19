import os
import secrets
import uuid

from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

from current_food_analysis import analyze_current_food
from adherence_monitoring import calculate_descriptive_adherence
from chatbot_engine import chatbot_response
from disease_explanation import explain_disease
from explanation_engine import explain_complete
from food_action_engine import evaluate_logged_food_actions
from food_matching import match_food
from food_recommendation import recommend_foods
from food_substitution import generate_substitutions
from meal_plan_generator import generate_daily_meal_plan
from nutrition_explanation import explain_food
from patient_profile import PatientProfileError, process_patient_profile
from weekly_meal_planner import generate_weekly_meal_plan
from workflow_contracts import (
    build_doctor_review_contract,
    build_monitoring_and_notification_contract,
)


ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE_DIR = ROOT / "recommendation_engine" / "knowledge_base"
security_scheme = HTTPBearer(auto_error=False)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ResponseModel(BaseModel):
    model_config = ConfigDict(extra="allow")


class PatientProfileRequest(StrictModel):
    patient_identifier: str = Field(min_length=1, max_length=128)
    age: float = Field(ge=0, le=120)
    gender_or_sex: Optional[str] = Field(default=None, max_length=64)
    height_cm: float = Field(gt=0, le=250)
    weight_kg: float = Field(gt=0, le=500)
    waist_cm: Optional[float] = Field(default=None, ge=20, le=300)
    diagnosed_conditions: List[str] = Field(min_length=1, max_length=20)
    disease_severity_or_stage: Optional[str] = Field(
        default=None,
        max_length=128,
    )
    laboratory_values: Optional[Dict[str, Any]] = None
    current_medications: List[str] = Field(default_factory=list, max_length=50)
    treatment_information: Optional[Dict[str, Any]] = None
    allergies: List[str] = Field(default_factory=list, max_length=50)
    food_intolerances: List[str] = Field(default_factory=list, max_length=50)
    dietary_preferences: List[str] = Field(default_factory=list, max_length=50)
    activity_level: Optional[str] = Field(default=None, max_length=64)
    sleep_duration_hours: Optional[float] = Field(default=None, ge=0, le=24)
    water_intake_liters: Optional[float] = Field(default=None, ge=0, le=20)
    smoking_status: Optional[str] = Field(default=None, max_length=64)
    alcohol_consumption: Optional[str] = Field(default=None, max_length=64)
    health_goals: List[str] = Field(default_factory=list, max_length=50)
    food_budget: Optional[Dict[str, Any]] = None
    cuisine_preference: List[str] = Field(default_factory=list, max_length=50)
    current_food_structure: Optional[Dict[str, Any]] = None


class FoodLogRequest(StrictModel):
    meal_date: Optional[str] = Field(default=None, max_length=32)
    meal_type: Optional[str] = Field(default=None, max_length=64)
    food_name: str = Field(min_length=1, max_length=256)
    quantity: Optional[float] = Field(default=None, gt=0)
    quantity_unit: Optional[str] = Field(
        default=None,
        min_length=1,
        max_length=32,
    )
    preparation_method: Optional[str] = Field(default=None, max_length=128)
    meal_time: Optional[str] = Field(default=None, max_length=32)


class FoodAnalysisRequest(StrictModel):
    profile: PatientProfileRequest
    food_logs: List[FoodLogRequest] = Field(min_length=1, max_length=100)


class CompleteAnalysisRequest(StrictModel):
    profile: PatientProfileRequest
    food_logs: List[FoodLogRequest] = Field(min_length=1, max_length=100)


class RecommendationRequest(StrictModel):
    profile: PatientProfileRequest
    food_logs: List[FoodLogRequest] = Field(
        default_factory=list,
        max_length=100,
    )


class AlternativeRequest(StrictModel):
    profile: PatientProfileRequest
    current_food_name: str = Field(min_length=1, max_length=256)


class MealPlanRequest(StrictModel):
    profile: PatientProfileRequest
    food_logs: List[FoodLogRequest] = Field(
        default_factory=list,
        max_length=100,
    )


class DiseaseExplanationRequest(StrictModel):
    disease_name: str = Field(min_length=1, max_length=128)


class FoodExplanationRequest(StrictModel):
    profile: PatientProfileRequest
    food_name: str = Field(min_length=1, max_length=256)


class ChatbotRequest(StrictModel):
    query: str = Field(min_length=1, max_length=1000)


class AdherenceRequest(StrictModel):
    planned_meals: List[Dict[str, Any]] = Field(
        default_factory=list,
        max_length=100,
    )
    completed_meals: List[Dict[str, Any]] = Field(
        default_factory=list,
        max_length=100,
    )
    replacements: List[Dict[str, Any]] = Field(
        default_factory=list,
        max_length=100,
    )
    weight_history: List[Dict[str, Any]] = Field(
        default_factory=list,
        max_length=100,
    )


class ErrorResponse(ResponseModel):
    detail: str


ERROR_RESPONSES = {
    401: {"model": ErrorResponse},
    403: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
}


class HealthResponse(ResponseModel):
    status: str
    clinical_use_allowed: bool
    research_mode: bool


class SupportedDisease(ResponseModel):
    disease_id: str
    disease_name: str
    review_status: str


class SupportedDiseasesResponse(ResponseModel):
    supported_diseases: List[SupportedDisease]
    clinical_use_allowed: bool


class SafetyResponse(ResponseModel):
    status: str
    clinical_use_allowed: bool
    patient_consumption_allowed: bool
    allergen_unknown_policy: str
    disease_rule_status: str
    doctor_review_required: bool


class ProfileResultResponse(ResponseModel):
    profile: Dict[str, Any]
    bmi: Dict[str, Any]
    missing_information: List[str]
    review_required: bool
    processed_at: str
    status: str


class FoodAnalysisResponse(ResponseModel):
    profile_summary: Dict[str, Any]
    current_food_analysis: Dict[str, Any]
    clinical_use_allowed: bool


class CompleteAnalysisResponse(ResponseModel):
    request_id: str
    status: str
    mode: str
    patient_profile_summary: Dict[str, Any]
    current_food_analysis: Dict[str, Any]
    food_actions: Dict[str, Any]
    recommendations: Dict[str, Any]
    daily_meal_plan: Dict[str, Any]
    weekly_meal_plan: Dict[str, Any]
    explanation: Dict[str, Any]
    doctor_review_contract: Dict[str, Any]
    missing_information: List[Any]
    doctor_review_required: bool
    clinical_use_allowed: bool
    research_mode: bool


class FoodActionsResponse(ResponseModel):
    request_id: str
    patient_profile_summary: Dict[str, Any]
    current_food_analysis: Dict[str, Any]
    food_actions: Dict[str, Any]
    doctor_review_required: bool
    clinical_use_allowed: bool


class FoodRecommendationResponse(ResponseModel):
    status: str
    mode: str
    request_id: Optional[str]
    patient_profile: Dict[str, Any]
    current_food_analysis: Dict[str, Any]
    recommendations: List[Dict[str, Any]]
    blocked_candidates: List[Dict[str, Any]]
    food_alternatives: List[Dict[str, Any]]
    missing_information: List[Any]
    safety_warnings: List[str]
    doctor_review_required: bool
    clinical_use_allowed: bool
    generated_at: str


class AlternativeResponse(ResponseModel):
    request_id: str
    status: str
    mode: str
    patient_profile: Dict[str, Any]
    current_food: str
    alternatives: List[Dict[str, Any]]
    doctor_review_required: bool
    clinical_use_allowed: bool


class MealPlanResponse(ResponseModel):
    status: str
    mode: str
    clinical_use_allowed: bool
    generated_at: str
    request_id: Optional[str] = None
    meals: Optional[List[Dict[str, Any]]] = None
    days: Optional[List[Dict[str, Any]]] = None
    validation: Optional[Dict[str, Any]] = None
    reason: Optional[str] = None


class DiseaseExplanationResponse(ResponseModel):
    status: str
    disease_name: str
    request_id: Optional[str] = None
    disease_id: Optional[str] = None
    description: Optional[str] = None
    general_mechanism: Optional[str] = None
    known_causes: Optional[List[Any]] = None
    known_risk_factors: Optional[List[Any]] = None
    common_symptoms: Optional[List[Any]] = None
    nutrition_considerations: Optional[List[Any]] = None
    source_reference: Optional[str] = None
    source_title: Optional[str] = None
    source_publication_date: Optional[str] = None
    evidence_status: Optional[str] = None
    review_status: Optional[str] = None
    individual_causation_notice: Optional[str] = None
    clinical_use_allowed: bool


class FoodExplanationResponse(ResponseModel):
    status: str
    food_name: Optional[str] = None
    request_id: Optional[str] = None
    nutrition_basis: Optional[str] = None
    source_reference: Optional[str] = None
    source_version: Optional[str] = None
    nutrition_source: Optional[str] = None
    missing_nutrients: Optional[List[str]] = None
    allergen_status: Optional[str] = None
    data_quality_status: Optional[str] = None
    clinical_use_allowed: bool
    notice: Optional[str] = None


class ChatbotResponse(ResponseModel):
    status: str
    response: str
    clinical_use_allowed: bool
    request_id: Optional[str] = None
    intent: Optional[str] = None
    source_reference: Optional[str] = None
    source_title: Optional[str] = None
    evidence_status: Optional[str] = None


class AdherenceResponse(ResponseModel):
    status: str
    metric_definition: Dict[str, Any]
    planned_meal_count: int
    completed_meal_count: int
    meal_plan_completion_rate: Optional[float]
    replacement_count: int
    replacement_records: List[Dict[str, Any]]
    bmi_history: List[Dict[str, Any]]
    experimental_ml_predictions: str
    clinical_use_allowed: bool
    calculated_at: str
    request_id: Optional[str] = None


class MonitoringNotificationResponse(ResponseModel):
    notification_id: str
    patient_id: str
    notification_type: str
    language: str
    title: str
    message: str
    adherence_snapshot: Dict[str, Any]
    experimental_ml_predictions_used: bool
    clinical_use_allowed: bool
    timestamp_utc: str


def require_research_access():
    enabled = os.getenv(
        "ENABLE_RECOMMENDATION_RESEARCH",
        "false",
    ).lower() == "true"
    if not enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Recommendation research mode is disabled.",
        )


def require_api_key(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(
        security_scheme
    ),
):
    expected = os.getenv("RECOMMENDATION_API_KEY", "")
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Recommendation API authentication is not configured.",
        )
    if credentials is None or not secrets.compare_digest(
        credentials.credentials,
        expected,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )


def load_supported_diseases():
    path = KNOWLEDGE_DIR / "disease_information.json"
    if not path.is_file():
        return {}
    import json

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def create_recommendation_router(catalogue):
    router = APIRouter(prefix="/recommendation")

    @router.get("/health", response_model=HealthResponse)
    def health():
        return {
            "status": "READY",
            "clinical_use_allowed": False,
            "research_mode": (
                os.getenv(
                    "ENABLE_RECOMMENDATION_RESEARCH",
                    "false",
                ).lower()
                == "true"
            ),
        }

    @router.get(
        "/supported-diseases",
        response_model=SupportedDiseasesResponse,
    )
    def supported_diseases():
        diseases = load_supported_diseases()
        return {
            "supported_diseases": [
                {
                    "disease_id": disease_id,
                    "disease_name": data["disease_name"],
                    "review_status": data["review_status"],
                }
                for disease_id, data in diseases.items()
            ],
            "clinical_use_allowed": False,
        }

    @router.get("/safety", response_model=SafetyResponse)
    def safety():
        return {
            "status": "RESEARCH_ONLY",
            "clinical_use_allowed": False,
            "patient_consumption_allowed": False,
            "allergen_unknown_policy": "BLOCK",
            "disease_rule_status": "SYNTHETIC_TEST_RULES",
            "doctor_review_required": True,
        }

    @router.post(
        "/analyze-profile",
        response_model=ProfileResultResponse,
        responses=ERROR_RESPONSES,
    )
    def analyze_profile(
        request: PatientProfileRequest,
        _access=Depends(require_research_access),
        _auth=Depends(require_api_key),
    ):
        try:
            result = process_patient_profile(request.model_dump())
        except PatientProfileError as error:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(error),
            ) from error
        return result

    @router.post(
        "/analyze-food",
        response_model=FoodAnalysisResponse,
        responses=ERROR_RESPONSES,
    )
    def analyze_food(
        request: FoodAnalysisRequest,
        _access=Depends(require_research_access),
        _auth=Depends(require_api_key),
    ):
        profile = process_patient_profile(request.profile.model_dump())
        result = analyze_current_food(
            profile["profile"],
            [entry.model_dump() for entry in request.food_logs],
            catalogue,
        )
        return {
            "profile_summary": profile,
            "current_food_analysis": result,
            "clinical_use_allowed": False,
        }

    @router.post(
        "/complete-analysis",
        response_model=CompleteAnalysisResponse,
        responses=ERROR_RESPONSES,
    )
    def complete_analysis(
        request: CompleteAnalysisRequest,
        _access=Depends(require_research_access),
        _auth=Depends(require_api_key),
    ):
        profile = process_patient_profile(request.profile.model_dump())
        profile_data = profile["profile"]
        food_logs = [
            entry.model_dump() for entry in request.food_logs
        ]
        analysis = analyze_current_food(
            profile_data,
            food_logs,
            catalogue,
        )
        recommendation = recommend_foods(
            profile_data,
            food_logs,
            catalogue,
        )
        daily_plan = generate_daily_meal_plan(
            profile_data,
            food_logs,
            catalogue,
        )
        weekly_plan = generate_weekly_meal_plan(
            profile_data,
            food_logs,
            catalogue,
        )
        explanation = explain_complete(
            profile_data,
            recommendation,
        )
        food_actions = evaluate_logged_food_actions(
            profile_data,
            analysis.get("analysed_foods", []),
            catalogue,
        )
        doctor_review = build_doctor_review_contract(
            patient_id=profile_data["patient_identifier"],
            doctor_id=None,
            analysis_summary=analysis,
            food_actions=food_actions,
        )
        return {
            "request_id": str(uuid.uuid4()),
            "status": "PARTIAL_RESEARCH_RESULT",
            "mode": "RESEARCH_ONLY",
            "patient_profile_summary": profile,
            "current_food_analysis": analysis,
            "food_actions": food_actions,
            "recommendations": recommendation,
            "daily_meal_plan": daily_plan,
            "weekly_meal_plan": weekly_plan,
            "explanation": explanation,
            "doctor_review_contract": doctor_review,
            "missing_information": (
                analysis["missing_information"]
                + profile["missing_information"]
            ),
            "doctor_review_required": True,
            "clinical_use_allowed": False,
            "research_mode": True,
        }

    @router.post(
        "/food-actions",
        response_model=FoodActionsResponse,
        responses=ERROR_RESPONSES,
    )
    def food_actions_endpoint(
        request: FoodAnalysisRequest,
        _access=Depends(require_research_access),
        _auth=Depends(require_api_key),
    ):
        profile = process_patient_profile(request.profile.model_dump())
        profile_data = profile["profile"]
        food_logs = [entry.model_dump() for entry in request.food_logs]
        analysis = analyze_current_food(profile_data, food_logs, catalogue)
        actions = evaluate_logged_food_actions(
            profile_data,
            analysis.get("analysed_foods", []),
            catalogue,
        )
        return {
            "request_id": str(uuid.uuid4()),
            "patient_profile_summary": profile,
            "current_food_analysis": analysis,
            "food_actions": actions,
            "doctor_review_required": True,
            "clinical_use_allowed": False,
        }

    @router.post(
        "/foods",
        response_model=FoodRecommendationResponse,
        responses=ERROR_RESPONSES,
    )
    def foods(
        request: RecommendationRequest,
        _access=Depends(require_research_access),
        _auth=Depends(require_api_key),
    ):
        profile = process_patient_profile(request.profile.model_dump())
        result = recommend_foods(
            profile["profile"],
            [entry.model_dump() for entry in request.food_logs],
            catalogue,
        )
        result["request_id"] = str(uuid.uuid4())
        return result

    @router.post(
        "/food-alternatives",
        response_model=AlternativeResponse,
        responses=ERROR_RESPONSES,
    )
    def food_alternatives(
        request: AlternativeRequest,
        _access=Depends(require_research_access),
        _auth=Depends(require_api_key),
    ):
        profile = process_patient_profile(request.profile.model_dump())
        alternatives = generate_substitutions(
            request.current_food_name,
            catalogue,
        )
        return {
            "request_id": str(uuid.uuid4()),
            "status": (
                "REVIEW_REQUIRED"
                if alternatives
                else "INSUFFICIENT_EVIDENCE"
            ),
            "mode": "RESEARCH_ONLY",
            "patient_profile": profile["profile"],
            "current_food": request.current_food_name,
            "alternatives": alternatives,
            "doctor_review_required": True,
            "clinical_use_allowed": False,
        }

    @router.post(
        "/meal-plan",
        response_model=MealPlanResponse,
        responses=ERROR_RESPONSES,
    )
    def meal_plan(
        request: MealPlanRequest,
        _access=Depends(require_research_access),
        _auth=Depends(require_api_key),
    ):
        profile = process_patient_profile(request.profile.model_dump())
        result = generate_daily_meal_plan(
            profile["profile"],
            [entry.model_dump() for entry in request.food_logs],
            catalogue,
        )
        result["request_id"] = str(uuid.uuid4())
        return result

    @router.post(
        "/weekly-meal-plan",
        response_model=MealPlanResponse,
        responses=ERROR_RESPONSES,
    )
    def weekly_meal_plan(
        request: MealPlanRequest,
        _access=Depends(require_research_access),
        _auth=Depends(require_api_key),
    ):
        profile = process_patient_profile(request.profile.model_dump())
        result = generate_weekly_meal_plan(
            profile["profile"],
            [entry.model_dump() for entry in request.food_logs],
            catalogue,
        )
        result["request_id"] = str(uuid.uuid4())
        return result

    @router.post(
        "/explain-disease",
        response_model=DiseaseExplanationResponse,
        responses=ERROR_RESPONSES,
    )
    def explain_disease_endpoint(
        request: DiseaseExplanationRequest,
        _access=Depends(require_research_access),
        _auth=Depends(require_api_key),
    ):
        result = explain_disease(request.disease_name)
        result["request_id"] = str(uuid.uuid4())
        return result

    @router.post(
        "/explain-food",
        response_model=FoodExplanationResponse,
        responses=ERROR_RESPONSES,
    )
    def explain_food_endpoint(
        request: FoodExplanationRequest,
        _access=Depends(require_research_access),
        _auth=Depends(require_api_key),
    ):
        profile = process_patient_profile(request.profile.model_dump())
        match = match_food(request.food_name, catalogue)
        if match["match_status"] != "MATCHED":
            return {
                "request_id": str(uuid.uuid4()),
                "status": "INSUFFICIENT_EVIDENCE",
                "food_name": request.food_name,
                "match_status": match["match_status"],
                "candidates": match["candidates"],
                "patient_profile": profile["profile"],
                "clinical_use_allowed": False,
            }
        result = explain_food(match["food"])
        result["request_id"] = str(uuid.uuid4())
        return result

    @router.post(
        "/chatbot",
        response_model=ChatbotResponse,
        responses=ERROR_RESPONSES,
    )
    def chatbot(
        request: ChatbotRequest,
        _access=Depends(require_research_access),
        _auth=Depends(require_api_key),
    ):
        result = chatbot_response(request.query)
        result["request_id"] = str(uuid.uuid4())
        return result

    @router.post(
        "/adherence",
        response_model=AdherenceResponse,
        responses=ERROR_RESPONSES,
    )
    def adherence(
        request: AdherenceRequest,
        _access=Depends(require_research_access),
        _auth=Depends(require_api_key),
    ):
        result = calculate_descriptive_adherence(
            request.planned_meals,
            request.completed_meals,
            request.replacements,
            request.weight_history,
        )
        result["request_id"] = str(uuid.uuid4())
        return result

    @router.post(
        "/monitoring-notification",
        response_model=MonitoringNotificationResponse,
        responses=ERROR_RESPONSES,
    )
    def monitoring_notification(
        request: AdherenceRequest,
        patient_id: str = "synthetic-patient",
        language: str = "english",
        _access=Depends(require_research_access),
        _auth=Depends(require_api_key),
    ):
        adherence_rep = calculate_descriptive_adherence(
            request.planned_meals,
            request.completed_meals,
            request.replacements,
            request.weight_history,
        )
        return build_monitoring_and_notification_contract(
            patient_id=patient_id,
            adherence_report=adherence_rep,
            language=language,
        )

    return router
