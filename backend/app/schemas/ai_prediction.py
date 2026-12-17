from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel


class ResearchPredictionRequest(BaseModel):
    patient_id: Optional[UUID] = None
    synthetic_data: bool = True
    override_features: Optional[dict[str, Any]] = None


class FoodPredictionResult(BaseModel):
    prediction: Optional[int] = None
    predicted_label: Optional[str] = None
    order_probability: Optional[float] = None
    class_probabilities: Optional[dict[str, float]] = None
    interpretation: str = "Synthetic food ordering prediction. Not nutritional suitability."
    clinical_use_allowed: bool = False
    patient_consumption_allowed: bool = False


class ResearchPredictionResponse(BaseModel):
    patient_id: UUID
    model_name: str
    research_only: bool = True
    prediction_status: str
    execution_time: float
    prediction_result: dict[str, Any]
    parsed_food_result: Optional[FoodPredictionResult] = None
    safety_notice: str


class FoodPredictionHistoryItem(BaseModel):
    prediction_id: UUID
    model_name: str
    prediction_status: str
    dish_name: Optional[str] = None
    cuisine_type: Optional[str] = None
    predicted_class: Optional[int] = None
    predicted_label: Optional[str] = None
    prediction_probability: Optional[float] = None
    interpretation: str = "Synthetic food ordering prediction. Not nutritional suitability."
    research_only: bool = True
    clinical_use_allowed: bool = False
    created_at: Optional[datetime] = None


class FoodPredictionHistoryResponse(BaseModel):
    items: list[FoodPredictionHistoryItem]
    total: int
    limit: int
    offset: int
    has_more: bool
    research_only: bool = True
    safety_notice: str = (
        "RESEARCH_ONLY: Predictions reflect synthetic ordering behaviour, "
        "not nutritional suitability or medical advice."
    )


class SyntheticFoodPredictionRequest(BaseModel):
    patient_id: Optional[UUID] = None
    synthetic_data: bool = True
    dish_name: str
    cuisine_type: str
    synthetic_profile_id: str = "default_research_profile"
    feature_overrides: Optional[dict[str, Any]] = None


class SyntheticFoodPredictionResponse(BaseModel):
    prediction_id: UUID
    patient_id: UUID
    model_name: str = "food_recommendation"
    model_version: str = "optimized_lightgbm"
    dish_name: str
    cuisine_type: str
    predicted_class: int
    predicted_label: str
    class_probabilities: dict[str, float]
    prediction_probability: float
    interpretation: str
    synthetic_data: bool = True
    research_only: bool = True
    clinical_use_allowed: bool = False
    patient_consumption_allowed: bool = False
    prediction_status: str = "success"
    execution_time: float
    created_at: Optional[datetime] = None
    safety_notice: str


class FoodCatalogResponse(BaseModel):
    dish_names: list[str]
    cuisine_types: list[str]
    synthetic_profiles: list[dict[str, str]]
    research_only: bool = True
