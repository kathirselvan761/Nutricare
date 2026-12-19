from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class MLSyntheticSinglePredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    synthetic_data: bool = True
    features: dict[str, Any]


class MLSyntheticCombinedPredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    synthetic_data: bool = True
    food: dict[str, Any]
    compliance: dict[str, Any]
    health: dict[str, Any]


class ExplainDiseaseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    disease: str = Field(..., min_length=1, max_length=120)
    language: str = Field(default="english", max_length=24)


class ExplainFoodRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    food_name: str = Field(..., min_length=1, max_length=160)
    diagnosed_conditions: list[str] = Field(default_factory=list)
    language: str = Field(default="english", max_length=24)


class FoodAlternativesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    food_name: str = Field(..., min_length=1, max_length=160)
    use_verified_synthetic_profile_if_incomplete: bool = False


class GenerateMealPlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scope: Literal["daily", "weekly"] = "daily"
    language: str = Field(default="english", max_length=24)
    use_verified_synthetic_profile_if_incomplete: bool = False
