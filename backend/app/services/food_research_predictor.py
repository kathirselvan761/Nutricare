from copy import deepcopy
from functools import lru_cache
import os
from typing import Any, Optional

import joblib
import numpy as np
import pandas as pd

from app import config
from app.services.feature_engineering import (
    FOOD_FEATURE_NAMES,
    NULLABLE_NUMERIC_FEATURES,
    FeatureValidationError,
    validate_synthetic_features,
)
from app.services.food_feature_mapper import get_verified_candidate_catalog

SYNTHETIC_FOOD_SAFETY_NOTICE = (
    "AI RESEARCH OUTPUT – NOT A MEDICAL RECOMMENDATION. "
    "These predictions describe synthetic food-ordering behaviour only. "
    "They do not establish nutritional suitability, medical safety, or dietary appropriateness."
)

# Documented training-compatible synthetic research profiles.
# All values match fitted categorical vocabularies and numeric ranges from model1_food.
_SYNTHETIC_PROFILES: dict[str, dict[str, Any]] = {
    "default_research_profile": {
        "label": "Synthetic Adult (Hypertension, Lightly Active)",
        "features": {
            "age": 35,
            "calculated_bmi": 26.5,
            "recorded_condition_count": 1,
            "condition_status_unknown": 0,
            "has_hypertension": 1,
            "has_type2_diabetes": 0,
            "has_high_cholesterol": 0,
            "has_prediabetes": 0,
            "has_anemia": 0,
            "has_obesity": 0,
            "has_lactose_intolerance": 0,
            "has_pcos": 0,
            "has_ibs": 0,
            "has_thyroid": 0,
            "has_gluten_intolerance": 0,
            "hour_sin": 0.0,
            "hour_cos": -1.0,
            "gender": "female",
            "activity_level": "lightly_active",
            "fitness_goal": "gain_muscle",
            "dietary_restrictions": "halal",
            "allergies": "eggs",
            "cuisine_preferences": "{'bengali': 0.41, 'north_indian': 0.54, 'biryani': 0.42}",
            "context_time_of_day": "10",
            "context_day": "0",
            "context_season": "autumn",
        },
    },
    "vegetarian_weight_loss_profile": {
        "label": "Synthetic Adult (Vegetarian, Weight Loss)",
        "features": {
            "age": 29,
            "calculated_bmi": 27.8,
            "recorded_condition_count": 0,
            "condition_status_unknown": 0,
            "has_hypertension": 0,
            "has_type2_diabetes": 0,
            "has_high_cholesterol": 0,
            "has_prediabetes": 0,
            "has_anemia": 0,
            "has_obesity": 0,
            "has_lactose_intolerance": 0,
            "has_pcos": 0,
            "has_ibs": 0,
            "has_thyroid": 0,
            "has_gluten_intolerance": 0,
            "hour_sin": 0.5,
            "hour_cos": -0.8660254,
            "gender": "male",
            "activity_level": "moderately_active",
            "fitness_goal": "lose_weight",
            "dietary_restrictions": "vegetarian",
            "allergies": "unknown",
            "cuisine_preferences": "{'bengali': 0.41, 'north_indian': 0.54, 'biryani': 0.42}",
            "context_time_of_day": "13",
            "context_day": "2",
            "context_season": "summer",
        },
    },
}


class FoodResearchModelError(Exception):
    """Raised when the local Food Recommendation research model cannot run."""

    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


def get_synthetic_food_catalog() -> dict[str, Any]:
    """Return verified candidate dishes, cuisines, and synthetic profile descriptors."""
    catalog = get_verified_candidate_catalog()
    profiles = [
        {"id": profile_id, "label": info["label"]}
        for profile_id, info in _SYNTHETIC_PROFILES.items()
    ]
    return {
        "dish_names": catalog["dish_names"],
        "cuisine_types": catalog["cuisine_types"],
        "synthetic_profiles": profiles,
    }


def build_synthetic_food_features(
    dish_name: str,
    cuisine_type: str,
    synthetic_profile_id: str = "default_research_profile",
    feature_overrides: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Assemble and strictly validate 28 synthetic Food Recommendation features."""
    profile_key = (synthetic_profile_id or "default_research_profile").strip()
    if profile_key not in _SYNTHETIC_PROFILES:
        raise FeatureValidationError(
            missing_fields=[],
            detail=f"Unknown synthetic_profile_id: {profile_key}",
        )

    cleaned_dish = dish_name.strip() if isinstance(dish_name, str) else ""
    cleaned_cuisine = cuisine_type.strip() if isinstance(cuisine_type, str) else ""
    catalog = get_verified_candidate_catalog()
    if cleaned_dish not in catalog["dish_names"]:
        raise FeatureValidationError(
            missing_fields=[],
            detail=f"Unsupported dish_name candidate: {dish_name!r}",
        )
    if cleaned_cuisine not in catalog["cuisine_types"]:
        raise FeatureValidationError(
            missing_fields=[],
            detail=f"Unsupported cuisine_type candidate: {cuisine_type!r}",
        )

    assembled: dict[str, Any] = deepcopy(_SYNTHETIC_PROFILES[profile_key]["features"])
    assembled["dish_name"] = cleaned_dish
    assembled["cuisine_type"] = cleaned_cuisine

    if feature_overrides:
        if not isinstance(feature_overrides, dict):
            raise FeatureValidationError(
                missing_fields=[],
                detail="feature_overrides must be a JSON object",
            )
        unexpected = sorted(set(feature_overrides.keys()) - set(FOOD_FEATURE_NAMES))
        if unexpected:
            raise FeatureValidationError(
                missing_fields=[],
                unexpected_fields=unexpected,
                detail=f"Unexpected feature overrides: {', '.join(unexpected)}",
            )
        assembled.update(feature_overrides)

    return validate_synthetic_features("food_recommendation", assembled)


@lru_cache(maxsize=1)
def _load_food_model(model_path: str):
    if not os.path.exists(model_path):
        raise FoodResearchModelError(
            503,
            "Food recommendation model artifact is not available on the server.",
        )
    try:
        return joblib.load(model_path)
    except Exception as exc:
        raise FoodResearchModelError(
            500,
            f"Unable to load Food recommendation model artifact: {exc}",
        )


def run_synthetic_food_model(features: dict[str, Any]) -> dict[str, Any]:
    """Execute the trained Food Recommendation LightGBM pipeline on validated synthetic features."""
    validated = validate_synthetic_features("food_recommendation", features)
    model = _load_food_model(config.FOOD_RECOMMENDATION_MODEL_PATH)

    prepared_row: dict[str, Any] = {}
    for col in FOOD_FEATURE_NAMES:
        val = validated[col]
        if val is None and (col in NULLABLE_NUMERIC_FEATURES or col.startswith("has_")):
            prepared_row[col] = np.nan
        else:
            prepared_row[col] = val

    df = pd.DataFrame([prepared_row], columns=list(FOOD_FEATURE_NAMES))
    try:
        raw_pred = model.predict(df)[0]
        predicted_class = int(raw_pred.item() if hasattr(raw_pred, "item") else raw_pred)
        raw_probs = model.predict_proba(df)[0]
        prob_0 = float(raw_probs[0].item() if hasattr(raw_probs[0], "item") else raw_probs[0])
        prob_1 = float(raw_probs[1].item() if hasattr(raw_probs[1], "item") else raw_probs[1])
    except Exception as exc:
        raise FoodResearchModelError(500, f"Food model inference failed: {exc}")

    predicted_label = "ordered" if predicted_class == 1 else "not_ordered"
    interpretation = (
        "Class 1: ORDERED – Predicted synthetic ordering behaviour only. "
        "Does not establish nutritional suitability, medical safety, or dietary appropriateness."
        if predicted_class == 1
        else "Class 0: NOT ORDERED – Predicted synthetic ordering behaviour only. "
        "Does not establish nutritional suitability, medical safety, or dietary appropriateness."
    )

    return {
        "status": "SUCCESS",
        "model": "food_recommendation",
        "model_version": "optimized_lightgbm",
        "prediction": predicted_class,
        "predicted_label": predicted_label,
        "class_probabilities": {
            "0": round(prob_0, 6),
            "1": round(prob_1, 6),
        },
        "input_feature_count": len(FOOD_FEATURE_NAMES),
        "mode": "RESEARCH_ONLY",
        "synthetic_data": True,
        "clinical_use_allowed": False,
        "patient_consumption_allowed": False,
        "interpretation": interpretation,
    }
