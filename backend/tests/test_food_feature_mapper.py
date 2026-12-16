import asyncio
import json
import uuid

import httpx
import pytest

from app.models import DietSurvey, HealthSurvey
from app.services.feature_engineering import FOOD_FEATURE_NAMES, FeatureValidationError
from app.services.food_feature_mapper import (
    build_mapped_food_features,
    get_verified_candidate_catalog,
    map_activity_level,
    map_allergies,
    map_context_day,
    map_context_season,
    map_context_time_of_day,
    map_cuisine_preferences,
    map_dietary_restrictions,
    map_fitness_goal,
    map_gender,
    select_candidate_dish,
)
from app.services.ml_client import MLClient


def _make_surveys(
    *,
    age: int | None = 32,
    gender: str | None = "Female",
    height_cm: float | None = 165.0,
    weight_kg: float | None = 62.0,
    activity_level: str | None = "Moderately Active",
    diagnosed_conditions: list[str] | None = None,
    food_preference: str | None = "Vegetarian",
    allergies: list[str] | None = None,
    dietary_restrictions: list[str] | None = None,
) -> tuple[HealthSurvey, DietSurvey]:
    pid = uuid.uuid4()
    hs = HealthSurvey(
        patient_id=pid,
        age=age,
        gender=gender,
        height_cm=height_cm,
        weight_kg=weight_kg,
        diagnosed_conditions=diagnosed_conditions,
        medications=[],
        activity_level=activity_level,
        smoking_status="Non-smoker",
    )
    ds = DietSurvey(
        patient_id=pid,
        food_preference=food_preference,
        allergies=allergies if allergies is not None else ["Peanuts", "Eggs"],
        dietary_restrictions=dietary_restrictions if dietary_restrictions is not None else ["Low-GI"],
        meals_per_day=3,
        water_intake_ml=2200,
    )
    return hs, ds


class TestFoodFeatureMapper:
    """Verify survey-to-ML mapping against fitted Food Recommendation contract."""

    def test_individual_categorical_mappings_and_unsupported_rejections(self):
        assert map_gender("Female") == "female"
        assert map_activity_level("Moderately Active") == "moderately_active"
        assert map_fitness_goal("Lose Weight") == "lose_weight"
        assert map_context_day("Monday") == "0"
        assert map_context_day(6) == "6"
        assert map_context_season("Winter Onset") == "winter_onset"

        hour_str, h_sin, h_cos = map_context_time_of_day(12)
        assert hour_str == "12"
        assert h_sin == pytest.approx(0.0, abs=1e-6)
        assert h_cos == pytest.approx(-1.0, abs=1e-6)

        with pytest.raises(FeatureValidationError):
            map_gender("nonbinary")
        with pytest.raises(FeatureValidationError):
            map_activity_level("extreme_athlete")
        with pytest.raises(FeatureValidationError):
            map_fitness_goal("bulk_only")
        with pytest.raises(FeatureValidationError):
            map_context_time_of_day(3)  # hour 3 not in fitted 7..23
        with pytest.raises(FeatureValidationError):
            map_context_day(9)
        with pytest.raises(FeatureValidationError):
            map_context_season("spring")

    def test_multiple_restrictions_allergies_and_cuisine_preferences(self):
        assert map_dietary_restrictions(["Low-GI", "Vegetarian"]) == "low_gi|vegetarian"
        assert map_dietary_restrictions(["Gluten-free"], food_preference="Non-Veg") == "no_gluten"
        with pytest.raises(FeatureValidationError):
            map_dietary_restrictions(["keto_carnivore"])

        assert map_allergies(["Peanuts", "Eggs"]) == "peanuts|eggs"
        assert map_allergies([]) == "unknown"
        assert map_allergies(None) == "unknown"
        with pytest.raises(FeatureValidationError):
            map_allergies(["sesame"])

        fitted_pref = "{'bengali': 0.41, 'north_indian': 0.54, 'biryani': 0.42}"
        assert map_cuisine_preferences(fitted_pref) == fitted_pref
        assert map_cuisine_preferences({"bengali": 0.41, "north_indian": 0.54, "biryani": 0.42}) == fitted_pref
        with pytest.raises(FeatureValidationError):
            map_cuisine_preferences(["bengali", "north_indian"])

    def test_candidate_dish_selection_catalog(self):
        catalog = get_verified_candidate_catalog()
        assert len(catalog["dish_names"]) == 58
        assert len(catalog["cuisine_types"]) == 12

        selected = select_candidate_dish("Khichdi", "North Indian")
        assert selected == {"dish_name": "khichdi", "cuisine_type": "north_indian"}

        with pytest.raises(FeatureValidationError):
            select_candidate_dish("avocado toast", "north_indian")
        with pytest.raises(FeatureValidationError):
            select_candidate_dish("khichdi", "mediterranean")

    def test_full_28_feature_mapping_nullable_conditions_and_wrapper(self):
        hs, ds = _make_surveys(diagnosed_conditions=None)
        features = build_mapped_food_features(
            hs,
            ds,
            fitness_goal="Maintain",
            cuisine_preferences="{'bengali': 0.41, 'north_indian': 0.54, 'biryani': 0.42}",
            dish_name="Khichdi",
            cuisine_type="North Indian",
            context_time_of_day=12,
            context_day="Wednesday",
            context_season="Winter",
        )

        assert len(features) == 28
        assert tuple(features.keys()) == FOOD_FEATURE_NAMES
        assert features["age"] == 32
        assert features["calculated_bmi"] == 22.77
        assert features["recorded_condition_count"] is None
        assert features["condition_status_unknown"] == 1
        assert features["dietary_restrictions"] == "low_gi|vegetarian"
        assert features["allergies"] == "peanuts|eggs"
        assert features["context_day"] == "2"

        # Verify exact MLClient outgoing wrapper using MockTransport (zero live calls)
        captured: list[dict] = []

        def handler(request: httpx.Request) -> httpx.Response:
            captured.append(json.loads(request.content.decode("utf-8")))
            return httpx.Response(200, json={"status": "SUCCESS", "prediction": 1})

        client = MLClient(base_url="https://ml.example.com", api_key="test-key")
        orig_async_client = httpx.AsyncClient
        httpx.AsyncClient = lambda *a, **kw: orig_async_client(transport=httpx.MockTransport(handler), **kw)
        try:
            asyncio.run(client.predict_food(features, synthetic_data=True))
        finally:
            httpx.AsyncClient = orig_async_client

        assert len(captured) == 1
        assert set(captured[0].keys()) == {"synthetic_data", "features"}
        assert captured[0]["synthetic_data"] is True
        assert tuple(captured[0]["features"].keys()) == FOOD_FEATURE_NAMES

    def test_missing_surveys_and_invalid_age_or_bmi_rejected(self):
        hs, ds = _make_surveys(diagnosed_conditions=["Hypertension"])

        with pytest.raises(FeatureValidationError):
            build_mapped_food_features(
                None,
                ds,
                fitness_goal="maintain",
                cuisine_preferences="{'bengali': 0.41, 'north_indian': 0.54, 'biryani': 0.42}",
                dish_name="khichdi",
                cuisine_type="north_indian",
                context_time_of_day=12,
                context_day=0,
                context_season="winter",
            )

        with pytest.raises(FeatureValidationError):
            build_mapped_food_features(
                hs,
                None,
                fitness_goal="maintain",
                cuisine_preferences="{'bengali': 0.41, 'north_indian': 0.54, 'biryani': 0.42}",
                dish_name="khichdi",
                cuisine_type="north_indian",
                context_time_of_day=12,
                context_day=0,
                context_season="winter",
            )

        bad_age_hs, _ = _make_surveys(age=0, diagnosed_conditions=["None"])
        with pytest.raises(FeatureValidationError):
            build_mapped_food_features(
                bad_age_hs,
                ds,
                fitness_goal="maintain",
                cuisine_preferences="{'bengali': 0.41, 'north_indian': 0.54, 'biryani': 0.42}",
                dish_name="khichdi",
                cuisine_type="north_indian",
                context_time_of_day=12,
                context_day=0,
                context_season="winter",
            )

        bad_bmi_hs, _ = _make_surveys(height_cm=-165.0, weight_kg=62.0, diagnosed_conditions=["None"])
        with pytest.raises(FeatureValidationError):
            build_mapped_food_features(
                bad_bmi_hs,
                ds,
                fitness_goal="maintain",
                cuisine_preferences="{'bengali': 0.41, 'north_indian': 0.54, 'biryani': 0.42}",
                dish_name="khichdi",
                cuisine_type="north_indian",
                context_time_of_day=12,
                context_day=0,
                context_season="winter",
            )
