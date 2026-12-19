"""
NutriCare AI - STEPS 15-18 Strict Schemas for NCD Knowledge, Indian Food & Daily Meal Plans.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field, field_validator

from chatbot.rag.chunking_schemas import _to_tuple
from chatbot.rag.source_schemas import RegistryBaseSchema, _parse_str_tuple, _validate_non_empty_text


SeasonType = Literal["summer", "monsoon", "winter", "all_season"]
DietPreference = Literal["vegetarian", "vegan", "eggetarian", "non_vegetarian"]
MealSlotName = Literal["breakfast", "mid_morning", "lunch", "evening_snack", "dinner"]


class NcdConditionGuide(RegistryBaseSchema):
    """Structured educational guide for an NCD / chronic metabolic condition."""

    condition_id: str
    display_name: str
    verified_corpus_sources: tuple[str, ...]
    corpus_governance_note: str
    core_educational_points: tuple[str, ...]
    helpful_dietary_patterns: tuple[str, ...]
    foods_to_limit_or_moderate: tuple[str, ...]
    warning_signs_seek_care: tuple[str, ...]
    missing_numeric_guidance_note: str
    clinical_use_allowed: Literal[False] = False

    @field_validator(
        "verified_corpus_sources",
        "core_educational_points",
        "helpful_dietary_patterns",
        "foods_to_limit_or_moderate",
        "warning_signs_seek_care",
        mode="before",
    )
    @classmethod
    def val_strs(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value, min_items=1, unique=False)


class IndianFoodItem(RegistryBaseSchema):
    """Educational Tamil Nadu / Indian regional food reference entry (zero invented nutrition numbers)."""

    food_id: str
    english_name: str
    tamil_name: str
    tanglish_name: str
    region_focus: Literal["tamil_nadu", "south_indian", "pan_indian"]
    meal_slots: tuple[MealSlotName, ...]
    diet_types: tuple[DietPreference, ...]
    seasons: tuple[SeasonType, ...]
    qualitative_profile: tuple[str, ...]
    healthy_preparation_note: str
    healthy_alternatives: tuple[str, ...] = ()
    suitable_conditions: tuple[str, ...] = ()
    caution_conditions: tuple[str, ...] = ()
    allergen_tags: tuple[str, ...] = ()
    data_provenance: Literal["PROVISIONAL_EDUCATIONAL_REFERENCE_PENDING_IFCT"] = (
        "PROVISIONAL_EDUCATIONAL_REFERENCE_PENDING_IFCT"
    )
    nutrient_composition_note: str = (
        "Exact gram/micronutrient tables intentionally omitted pending vetted ICMR-NIN IFCT ingestion."
    )
    allergen_status: Literal["ESTABLISHED_CURATED_REFERENCE", "NOT_ESTABLISHED"] = (
        "ESTABLISHED_CURATED_REFERENCE"
    )


class SeasonalNutritionGuide(RegistryBaseSchema):
    """Season-specific educational hydration, spoilage, and Tamil Nadu produce guidance."""

    season: Literal["summer", "monsoon", "winter"]
    hydration_focus: str
    food_safety_notes: tuple[str, ...]
    encouraged_regional_foods: tuple[str, ...]
    caution_foods: tuple[str, ...]
    disclaimer: str


class FoodConflictCheckResult(RegistryBaseSchema):
    """Safety conflict assessment checking a food item against allergies & medical conditions."""

    food_id: str
    food_name: str
    is_safe_candidate: bool
    allergen_conflicts: tuple[str, ...] = ()
    condition_cautions: tuple[str, ...] = ()
    suggested_safe_swaps: tuple[str, ...] = ()


class PersonalizedNutritionBrief(RegistryBaseSchema):
    """Educational summary derived from a synthetic or explicit non-identifying profile."""

    bmi_value: float = Field(gt=5.0, lt=100.0)
    bmi_category_who_global: str
    bmi_asian_cutoff_note: str
    active_conditions: tuple[str, ...]
    active_allergies: tuple[str, ...]
    dietary_restrictions: tuple[str, ...]
    season: Literal["summer", "monsoon", "winter"]
    language: Literal["english", "tamil", "tanglish"]
    prioritized_educational_points: tuple[str, ...]
    condition_guides: tuple[NcdConditionGuide, ...]
    recommended_indian_foods: tuple[IndianFoodItem, ...]
    seasonal_guide: SeasonalNutritionGuide
    profile_source: Literal["synthetic_test_profile", "user_provided_anonymous_preferences"]
    clinical_use_allowed: Literal[False] = False
    disclaimer: str


class DailyMealPlanRequest(RegistryBaseSchema):
    """Request schema for POST /api/v1/chatbot/meal-plan."""

    diet_preference: DietPreference = "vegetarian"
    conditions: tuple[str, ...] = ()
    allergies: tuple[str, ...] = ()
    dietary_restrictions: tuple[str, ...] = ()
    current_medications: tuple[str, ...] = ()
    ckd_stage_or_labs_provided: bool = False
    season: Literal["summer", "monsoon", "winter"] = "summer"
    language: Literal["english", "tamil", "tanglish"] = "english"
    goal: str = "balanced_health_education"
    profile_source: Literal["synthetic_test_profile", "user_provided_anonymous_preferences"] = "synthetic_test_profile"

    @field_validator("conditions", "allergies", "dietary_restrictions", "current_medications", mode="before")
    @classmethod
    def val_lists(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value, min_items=0, unique=True)

    @field_validator("goal")
    @classmethod
    def val_goal(cls, value: str) -> str:
        return _validate_non_empty_text(value, "goal")


class PlannedMealSlot(RegistryBaseSchema):
    """Single safe educational meal slot with allergy & sodium/sugar guidance."""

    slot: MealSlotName
    suggested_food: IndianFoodItem
    portion_and_preparation_tip: str
    safe_alternatives: tuple[str, ...] = ()


class DailyMealPlanResponse(RegistryBaseSchema):
    """Fail-safe daily educational South Indian meal suggestion response."""

    success: bool = True
    diet_preference: DietPreference
    season: Literal["summer", "monsoon", "winter"]
    language: Literal["english", "tamil", "tanglish"]
    allergens_excluded: tuple[str, ...] = ()
    conditions_considered: tuple[str, ...] = ()
    meal_slots: tuple[PlannedMealSlot, ...]
    hydration_note: str
    seasonal_guidance: SeasonalNutritionGuide
    warnings: tuple[str, ...] = ()
    profile_source: Literal["synthetic_test_profile", "user_provided_anonymous_preferences"]
    data_provenance_notice: str
    clinical_use_allowed: Literal[False] = False
    patient_facing_allowed: Literal[False] = False
    disclaimer: str

    @field_validator("meal_slots", mode="before")
    @classmethod
    def val_slots(cls, value: object) -> tuple:
        return _to_tuple(value)
