from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class NutritionalFoodResponse(BaseModel):
    id: UUID
    food_code: str
    food_name: str
    food_category: str
    meal_categories: list[str]
    cuisine: str
    serving_size: str
    calories: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fibre_g: float
    sugar_g: Optional[float] = None
    sodium_mg: Optional[float] = None
    micronutrients: Optional[dict[str, Any]] = None
    ingredients: list[str]
    allergens: list[str]
    dietary_category: str
    restrictions_supported: list[str]
    data_source: str
    source_reference: str
    verification_status: str

    class Config:
        orm_mode = True


class NutritionalSuggestionItemResponse(BaseModel):
    id: UUID
    food_id: UUID
    food_code: str
    food_name: str
    cuisine: str
    serving_size: str
    meal_category: str
    calories: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fibre_g: float
    sugar_g: Optional[float] = None
    sodium_mg: Optional[float] = None
    dietary_category: str
    allergens: list[str]
    ingredients: list[str]
    score: float
    review_status: str
    explanation: str
    limitations: Optional[str] = None
    data_source: str
    source_reference: str


class NutritionalMealGroupResponse(BaseModel):
    meal_category: str
    items: list[NutritionalSuggestionItemResponse] = Field(default_factory=list)
    empty_message: Optional[str] = None


class NutritionalAnalysisResponse(BaseModel):
    analysis_id: UUID
    suggestion_id: UUID
    patient_id: UUID
    engine_version: str
    data_completeness: str
    missing_fields: list[str] = Field(default_factory=list)
    bmi: Optional[float] = None
    excluded_categories: list[str] = Field(default_factory=list)
    overall_review_status: str
    patient_summary: dict[str, Any]
    meal_groups: list[NutritionalMealGroupResponse] = Field(default_factory=list)
    created_at: Optional[datetime] = None
    clinical_disclaimer: str = (
        "Decision-support suggestions only based on verified food composition data. "
        "Not a medical prescription; requires qualified clinician review."
    )


class NutritionalEngineStatusResponse(BaseModel):
    status: str
    engine_version: str
    verified_food_count: int
    data_sources: list[str]
    meal_categories: list[str]
    independent_of_ml_models: bool = True
    clinical_disclaimer: str
