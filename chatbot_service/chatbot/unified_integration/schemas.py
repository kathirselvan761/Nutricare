"""
NutriCare AI - STEP 35 Strict Pydantic Schemas for Complete System Integration.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field, field_validator

from chatbot.config import MAX_MESSAGE_LENGTH
from chatbot.rag.source_schemas import RegistryBaseSchema, _validate_non_empty_text


class IntegratedPatientInput(RegistryBaseSchema):
    """Unified patient profile compatible with both D:\\NutriCare_AI_ML and Chatbot."""

    patient_identifier: str = Field(min_length=1, max_length=128)
    age: float = Field(ge=0, le=120)
    gender_or_sex: str | None = Field(default=None, max_length=64)
    height_cm: float = Field(gt=30, le=250)
    weight_kg: float = Field(gt=1, le=500)
    waist_cm: float | None = Field(default=None, ge=20, le=300)
    diagnosed_conditions: list[str] = Field(min_length=1, max_length=20)
    disease_severity_or_stage: str | None = Field(default=None, max_length=128)
    laboratory_values: dict[str, Any] | None = None
    current_medications: list[str] = Field(default_factory=list, max_length=50)
    allergies: list[str] = Field(default_factory=list, max_length=50)
    food_intolerances: list[str] = Field(default_factory=list, max_length=50)
    dietary_preferences: list[str] = Field(default_factory=list, max_length=50)
    activity_level: str | None = Field(default=None, max_length=64)
    cuisine_preference: list[str] = Field(default_factory=list, max_length=50)
    season: Literal["summer", "monsoon", "winter"] = "summer"
    language: Literal["auto", "english", "tamil", "tanglish"] = "auto"


class IntegratedFoodLogInput(RegistryBaseSchema):
    """Single logged food item for real nutrition matching & action evaluation."""

    meal_date: str | None = Field(default=None, max_length=32)
    meal_type: str | None = Field(default=None, max_length=64)
    food_name: str = Field(min_length=1, max_length=256)
    quantity: float = Field(gt=0)
    quantity_unit: str = Field(min_length=1, max_length=32)
    preparation_method: str | None = Field(default=None, max_length=128)


class FoodActionRequest(RegistryBaseSchema):
    """Request for evaluating retention/modification/reduction/replacement/block actions."""

    profile: IntegratedPatientInput
    food_logs: list[IntegratedFoodLogInput] = Field(min_length=1, max_length=100)


class IntegratedCompleteRequest(RegistryBaseSchema):
    """End-to-end NutriCare request combining food logs, recommendation engine, and chatbot Q&A."""

    profile: IntegratedPatientInput
    food_logs: list[IntegratedFoodLogInput] = Field(min_length=1, max_length=100)
    query: str = Field(
        default="Summarize my food intake, disease cautions, and safe Indian food choices.",
        min_length=1,
        max_length=MAX_MESSAGE_LENGTH,
    )
    planned_meals: list[dict[str, Any]] = Field(default_factory=list, max_length=100)
    completed_meals: list[dict[str, Any]] = Field(default_factory=list, max_length=100)

    @field_validator("query")
    @classmethod
    def val_query(cls, value: str) -> str:
        return _validate_non_empty_text(value, "query")


class IntegratedCompleteResponse(RegistryBaseSchema):
    """Unified fail-closed response envelope combining Recommendation Engine + Multilingual Chatbot."""

    success: bool = True
    mode: Literal["RESEARCH_ONLY"] = "RESEARCH_ONLY"
    emergency: bool = False
    detected_language: str
    response_language: Literal["english", "tamil", "tanglish"]
    intent: str
    recommendation_engine_available: bool
    unified_database_record_count: int = Field(ge=0)
    patient_profile_summary: dict[str, Any]
    current_food_analysis: dict[str, Any]
    food_actions: dict[str, Any]
    recommendation_engine_output: dict[str, Any]
    daily_meal_plan: dict[str, Any]
    weekly_meal_plan: dict[str, Any]
    chatbot_educational_meal_suggestions: dict[str, Any]
    chatbot_response: str
    doctor_review_contract: dict[str, Any]
    monitoring_notification_contract: dict[str, Any]
    ml_safety_status: dict[str, Any]
    doctor_review_required: bool = True
    clinical_use_allowed: Literal[False] = False
    patient_facing_rag_allowed: Literal[False] = False
    live_ml_predictions_allowed: Literal[False] = False
    disclaimer: str
