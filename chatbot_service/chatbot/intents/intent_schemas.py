"""
NutriCare AI - STEP 13 Intent Schemas.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field, field_validator

from chatbot.rag.chunking_schemas import _to_tuple
from chatbot.rag.source_schemas import RegistryBaseSchema, _parse_str_tuple


IntentLabel = Literal[
    "emergency_red_flag",
    "unsupported_clinical_prescribing",
    "greeting_or_small_talk",
    "out_of_scope_query",
    "ml_research_explanation",
    "dietary_compliance_education",
    "health_trend_education",
    "diabetes_education",
    "hypertension_education",
    "dyslipidemia_cholesterol",
    "masld_fatty_liver",
    "ckd_kidney_nutrition",
    "obesity_weight_management",
    "anemia_nutrition",
    "thyroid_disorders",
    "pcos_nutrition",
    "digestive_disorders",
    "food_allergy_safety",
    "lactose_intolerance",
    "indian_food_nutrition",
    "tamil_nadu_food",
    "seasonal_food_guidance",
    "food_alternative_request",
    "daily_meal_suggestion",
    "bmi_explanation",
    "physical_activity_guidance",
    "medication_education",
    "general_nutrition_hydration",
]

RouteTarget = Literal[
    "emergency_safety",
    "deterministic_greeting",
    "deterministic_refusal",
    "ml_research_gateway",
    "meal_planner",
    "nutrition_knowledge",
    "research_rag",
    "general_gemini",
]

ConfidenceBand = Literal["high", "medium", "low"]


class IntentClassificationResult(RegistryBaseSchema):
    """Structured intent routing prediction with transparent signals."""

    primary_intent: IntentLabel
    secondary_intents: tuple[IntentLabel, ...] = ()
    confidence: float = Field(ge=0.0, le=1.0)
    confidence_band: ConfidenceBand
    route_target: RouteTarget
    requires_rag: bool
    detected_language: str
    matched_signals: tuple[str, ...] = ()
    reasoning: str

    @field_validator("secondary_intents", mode="before")
    @classmethod
    def val_sec(cls, value: object) -> tuple:
        return _to_tuple(value)

    @field_validator("matched_signals", mode="before")
    @classmethod
    def val_sig(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value, min_items=0, unique=True)
