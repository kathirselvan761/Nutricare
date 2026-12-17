import asyncio
import json
import uuid
from pathlib import Path

import httpx
import pytest

from app import config
from app.models import AiPrediction, DietSurvey, HealthSurvey
from app.services import ai_service
from app.services.feature_engineering import (
    COMPLIANCE_FEATURE_NAMES,
    FOOD_FEATURE_NAMES,
    HEALTH_FEATURE_NAMES,
    FeatureValidationError,
    build_all_features,
    build_compliance_features,
    build_food_features,
    build_health_features,
    calculate_bmi,
    extract_condition_flags,
    validate_synthetic_features,
)
from app.services.ml_client import MLClient

_REAL_ASYNC_CLIENT = httpx.AsyncClient


def _patch_ml_transport(monkeypatch, handler):
    transport = httpx.MockTransport(handler)

    def _mock_client(*args, **kwargs):
        kwargs["transport"] = transport
        return _REAL_ASYNC_CLIENT(*args, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", _mock_client)


def _sample_food_features() -> dict:
    return {
        "age": 35,
        "calculated_bmi": 22.77,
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
        "hour_cos": 0.866,
        "gender": "female",
        "activity_level": "moderately_active",
        "fitness_goal": "maintain",
        "dietary_restrictions": "no_gluten",
        "allergies": "eggs",
        "cuisine_preferences": "{'bengali': 0.41, 'north_indian': 0.54, 'biryani': 0.42}",
        "dish_name": "khichdi",
        "cuisine_type": "north_indian",
        "context_time_of_day": "12",
        "context_day": "0",
        "context_season": "winter",
    }


def _sample_compliance_features() -> dict:
    return {
        "health_compliance_rate": 0.82,
        "previous_week_compliance": 0.80,
        "weekly_compliance_change": 0.02,
        "compliance_rolling_3weeks": 0.79,
        "compliance_rolling_4weeks": 0.78,
        "compliance_std_4weeks": 0.03,
        "month": 12,
        "week_of_year": 50,
    }


def _sample_health_features() -> dict:
    return {
        "current_bmi": 22.77,
        "bmi_change": -0.3,
        "condition_severity_change": 0.0,
        "nutritional_gap_score": 0.15,
        "compliance_rate": 0.82,
        "compliance_improvement": 0.05,
        "previous_quarter_bmi": 23.07,
        "previous_quarter_compliance": 0.77,
        "quarterly_bmi_difference": -0.3,
        "quarterly_compliance_difference": 0.05,
        "bmi_rolling_2quarters": 22.92,
        "compliance_rolling_2quarters": 0.795,
        "quarter": 4,
        "health_trend": "improving",
    }


def _sample_all_features() -> dict:
    return {
        "food": _sample_food_features(),
        "compliance": _sample_compliance_features(),
        "health": _sample_health_features(),
    }


def _seed_patient_surveys(db_session, patient_id):
    hs = HealthSurvey(
        patient_id=patient_id,
        age=35,
        gender="Female",
        height_cm=165.0,
        weight_kg=62.0,
        diagnosed_conditions=["None"],
        medications=[],
        activity_level="Moderately Active",
        smoking_status="Non-smoker",
    )
    ds = DietSurvey(
        patient_id=patient_id,
        food_preference="Vegetarian",
        allergies=["Peanuts"],
        dietary_restrictions=["Gluten-free"],
        meals_per_day=3,
        water_intake_ml=2400,
    )
    db_session.add_all([hs, ds])
    db_session.commit()
    return hs, ds


@pytest.fixture(autouse=True)
def _reset_flags(monkeypatch):
    ai_service.clear_ai_status_cache()
    monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", False)
    yield
    ai_service.clear_ai_status_cache()


class TestMLClientRequestWrappers:
    """Verify exact outgoing JSON wrappers and Bearer header on MLClient."""

    def test_individual_and_combined_request_wrappers_and_bearer_header(self, monkeypatch):
        captured: list[tuple[str, dict, str | None]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content.decode("utf-8"))
            captured.append((request.url.path, body, request.headers.get("authorization")))
            return httpx.Response(200, json={"ok": True})

        _patch_ml_transport(monkeypatch, handler)
        client = MLClient(base_url="https://ml.example.com", api_key="secret-test-key")

        food = _sample_food_features()
        compliance = _sample_compliance_features()
        health = _sample_health_features()

        async def _invoke():
            await client.predict_food(food)
            await client.predict_compliance(compliance)
            await client.predict_health(health)
            await client.predict_all(food=food, compliance=compliance, health=health)

        asyncio.run(_invoke())

        assert len(captured) == 4

        for idx, expected_path in enumerate(
            ["/predict/food", "/predict/compliance", "/predict/health"]
        ):
            path, body, auth_header = captured[idx]
            assert path == expected_path
            assert auth_header == "Bearer secret-test-key"
            assert set(body.keys()) == {"synthetic_data", "features"}
            assert body["synthetic_data"] is True

        assert captured[0][1]["features"] == food
        assert captured[1][1]["features"] == compliance
        assert captured[2][1]["features"] == health

        all_path, all_body, all_auth = captured[3]
        assert all_path == "/predict/all"
        assert all_auth == "Bearer secret-test-key"
        assert set(all_body.keys()) == {"synthetic_data", "food", "compliance", "health"}
        assert all_body["synthetic_data"] is True
        assert all_body["food"] == food
        assert all_body["compliance"] == compliance
        assert all_body["health"] == health

    def test_missing_api_key_omits_auth_header_and_synthetic_fixtures_valid(self):
        no_key_client = MLClient(base_url="https://ml.example.com", api_key="")
        headers = no_key_client._build_headers()
        assert "Authorization" not in headers

        fixtures_path = Path(__file__).resolve().parent.parent / "scripts" / "synthetic_ml_fixtures.json"
        fixtures = json.loads(fixtures_path.read_text(encoding="utf-8"))
        assert fixtures["synthetic_data"] is True

        food = validate_synthetic_features(
            "food_recommendation", fixtures["food_recommendation"]["features"]
        )
        comp = validate_synthetic_features(
            "dietary_compliance", fixtures["dietary_compliance"]["features"]
        )
        health = validate_synthetic_features(
            "health_trend", fixtures["health_trend"]["features"]
        )
        combined = validate_synthetic_features("combined_all", fixtures["combined_all"])
        assert len(food) == 28
        assert len(comp) == 8
        assert len(health) == 14
        assert set(combined.keys()) == {"food", "compliance", "health"}


class TestAIResearchPredictions:
    """Mocked tests for feature contract, safety gating, and /api/ai/research/*."""

    def test_research_inference_disabled_blocks_prediction_and_saves_nothing(
        self, client, db_session, sample_patient, auth_headers, monkeypatch
    ):
        _seed_patient_surveys(db_session, sample_patient.id)

        # Case 1: Backend config disabled (default) -> 503
        res = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res.status_code == 503
        assert db_session.query(AiPrediction).count() == 0

    def test_nullable_numeric_features_and_missing_condition_history(
        self, client, db_session, auth_headers, monkeypatch
    ):
        # 1. Unknown diagnosed_conditions -> recorded_condition_count is None, unknown flag is 1
        unknown_flags = extract_condition_flags(None)
        assert unknown_flags["recorded_condition_count"] is None
        assert unknown_flags["condition_status_unknown"] == 1
        assert unknown_flags["has_hypertension"] == 0

        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        forwarded: list[tuple[str, dict]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            forwarded.append((request.url.path, json.loads(request.content.decode("utf-8"))))
            return httpx.Response(200, json={"status": "SUCCESS", "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        # 2. All 12 NULLABLE_NUMERIC_FEATURES accepted as None and preserved in JSON payload
        food_null = {
            **_sample_food_features(),
            "recorded_condition_count": None,
            "condition_status_unknown": 1,
        }
        comp_null = {
            **_sample_compliance_features(),
            "previous_week_compliance": None,
            "weekly_compliance_change": None,
            "compliance_rolling_3weeks": None,
            "compliance_rolling_4weeks": None,
            "compliance_std_4weeks": None,
        }
        health_null = {
            **_sample_health_features(),
            "previous_quarter_bmi": None,
            "previous_quarter_compliance": None,
            "quarterly_bmi_difference": None,
            "quarterly_compliance_difference": None,
            "bmi_rolling_2quarters": None,
            "compliance_rolling_2quarters": None,
        }

        res_all = client.post(
            "/api/ai/research/predict/all",
            json={"override_features": {"food": food_null, "compliance": comp_null, "health": health_null}},
            headers=auth_headers,
        )
        assert res_all.status_code == 200
        path, body = forwarded[-1]
        assert path == "/predict/all"
        assert body["food"]["recorded_condition_count"] is None
        for k in (
            "previous_week_compliance",
            "weekly_compliance_change",
            "compliance_rolling_3weeks",
            "compliance_rolling_4weeks",
            "compliance_std_4weeks",
        ):
            assert body["compliance"][k] is None
        for k in (
            "previous_quarter_bmi",
            "previous_quarter_compliance",
            "quarterly_bmi_difference",
            "quarterly_compliance_difference",
            "bmi_rolling_2quarters",
            "compliance_rolling_2quarters",
        ):
            assert body["health"][k] is None

    def test_numeric_ranges_integer_and_positive_constraints(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return httpx.Response(200, json={"status": "SUCCESS", "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        invalid_cases = [
            # NUMERIC_RANGES violations
            ("/api/ai/research/predict/food", {**_sample_food_features(), "recorded_condition_count": 12}),
            ("/api/ai/research/predict/food", {**_sample_food_features(), "hour_sin": 1.2}),
            ("/api/ai/research/predict/food", {**_sample_food_features(), "hour_cos": -1.1}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "health_compliance_rate": 1.05}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "weekly_compliance_change": -1.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "month": 13}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "week_of_year": 0}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "compliance_rate": -0.01}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "quarter": 5}),
            # INTEGER_FEATURES violations
            ("/api/ai/research/predict/food", {**_sample_food_features(), "recorded_condition_count": 1.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "month": 6.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "week_of_year": 10.2}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "quarter": 2.5}),
            # POSITIVE_FEATURES violations
            ("/api/ai/research/predict/health", {**_sample_health_features(), "previous_quarter_bmi": 0}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "bmi_rolling_2quarters": -19.5}),
            # has_* binary indicator violation
            ("/api/ai/research/predict/food", {**_sample_food_features(), "has_hypertension": 2}),
        ]

        for endpoint, bad_features in invalid_cases:
            res = client.post(
                endpoint,
                json={"override_features": bad_features},
                headers=auth_headers,
            )
            assert res.status_code == 422, f"Expected 422 for {endpoint}"

        assert db_session.query(AiPrediction).count() == 0

    def test_food_prediction_parsed_ordering_labels_mocked(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        mock_preds = iter([1, 0])

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            pred = next(mock_preds)
            prob_1 = 0.82 if pred == 1 else 0.14
            return httpx.Response(
                200,
                json={
                    "status": "SUCCESS",
                    "model": "food_recommendation",
                    "prediction": pred,
                    "input_feature_count": 28,
                    "mode": "RESEARCH_ONLY",
                    "clinical_use_allowed": False,
                    "patient_consumption_allowed": False,
                    "class_probabilities": {"0": round(1.0 - prob_1, 4), "1": prob_1},
                    "interpretation": "Synthetic food ordering prediction. Not nutritional suitability.",
                },
            )

        _patch_ml_transport(monkeypatch, handler)

        res1 = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res1.status_code == 200
        body1 = res1.json()
        assert body1["parsed_food_result"]["prediction"] == 1
        assert body1["parsed_food_result"]["predicted_label"] == "ordered"
        assert body1["parsed_food_result"]["order_probability"] == pytest.approx(0.82)
        assert body1["parsed_food_result"]["clinical_use_allowed"] is False
        assert "not nutritional suitability" in body1["parsed_food_result"]["interpretation"].lower()

        res0 = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res0.status_code == 200
        body0 = res0.json()
        assert body0["parsed_food_result"]["prediction"] == 0
        assert body0["parsed_food_result"]["predicted_label"] == "not_ordered"
        assert body0["parsed_food_result"]["order_probability"] == pytest.approx(0.14)
        assert db_session.query(AiPrediction).count() == 2

    def test_food_prediction_missing_fields_and_invalid_response_format(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        responses = iter([
            httpx.Response(200, json={"status": "SUCCESS"}),  # missing prediction field
            httpx.Response(200, json=["unexpected-list"]),    # invalid response format
        ])

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return next(responses)

        _patch_ml_transport(monkeypatch, handler)

        res_missing = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_missing.status_code == 200
        assert res_missing.json()["parsed_food_result"] is None

        res_invalid = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_invalid.status_code == 502
        assert db_session.query(AiPrediction).count() == 1

    def test_valid_feature_construction_and_invalid_feature_types(
        self, client, db_session, sample_patient, auth_headers, monkeypatch
    ):
        hs, ds = _seed_patient_surveys(db_session, sample_patient.id)
        hs.diagnosed_conditions = ["Hypertension", "Type 2 Diabetes"]
        db_session.commit()

        assert calculate_bmi(165.0, 62.0) == 22.77
        flags = extract_condition_flags(hs.diagnosed_conditions)
        assert flags["recorded_condition_count"] == 2
        assert flags["condition_status_unknown"] == 0
        assert flags["has_hypertension"] == 1
        assert flags["has_type2_diabetes"] == 1
        assert flags["has_anemia"] == 0

        food_extra = {
            "hour_sin": 0.5,
            "hour_cos": 0.866,
            "fitness_goal": "maintain",
            "cuisine_preferences": "{'bengali': 0.41, 'north_indian': 0.54, 'biryani': 0.42}",
            "dish_name": "khichdi",
            "cuisine_type": "north_indian",
            "context_time_of_day": "12",
            "context_day": "0",
            "context_season": "winter",
        }
        built_food = build_food_features(hs, ds, extra_features=food_extra)
        assert tuple(built_food.keys()) == FOOD_FEATURE_NAMES
        assert built_food["calculated_bmi"] == 22.77
        assert built_food["has_hypertension"] == 1

        comp_extra = _sample_compliance_features()
        built_comp = build_compliance_features(hs, ds, extra_features=comp_extra)
        assert tuple(built_comp.keys()) == COMPLIANCE_FEATURE_NAMES

        health_extra = {k: v for k, v in _sample_health_features().items() if k != "current_bmi"}
        built_health = build_health_features(hs, ds, extra_features=health_extra)
        assert tuple(built_health.keys()) == HEALTH_FEATURE_NAMES
        assert built_health["current_bmi"] == 22.77

        built_all = build_all_features(
            hs,
            ds,
            extra_features={"food": food_extra, "compliance": comp_extra, "health": health_extra},
        )
        assert set(built_all.keys()) == {"food", "compliance", "health"}

        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            raise AssertionError("ML predict must not be called on invalid feature types")

        _patch_ml_transport(monkeypatch, handler)

        bad_comp = _sample_compliance_features()
        bad_comp["health_compliance_rate"] = "high"
        res_comp = client.post(
            "/api/ai/research/predict/compliance",
            json={"override_features": bad_comp},
            headers=auth_headers,
        )
        assert res_comp.status_code == 422
        assert "health_compliance_rate" in res_comp.json()["detail"]

        bad_health = _sample_health_features()
        bad_health["current_bmi"] = "normal"
        res_health = client.post(
            "/api/ai/research/predict/health",
            json={"override_features": bad_health},
            headers=auth_headers,
        )
        assert res_health.status_code == 422
        assert "current_bmi" in res_health.json()["detail"]
        assert db_session.query(AiPrediction).count() == 0

    def test_nullable_numeric_features_and_missing_condition_history(
        self, client, db_session, auth_headers, monkeypatch
    ):
        # 1. Unknown diagnosed_conditions -> recorded_condition_count is None, unknown flag is 1
        unknown_flags = extract_condition_flags(None)
        assert unknown_flags["recorded_condition_count"] is None
        assert unknown_flags["condition_status_unknown"] == 1
        assert unknown_flags["has_hypertension"] == 0

        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        forwarded: list[tuple[str, dict]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            forwarded.append((request.url.path, json.loads(request.content.decode("utf-8"))))
            return httpx.Response(200, json={"status": "SUCCESS", "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        # 2. All 12 NULLABLE_NUMERIC_FEATURES accepted as None and preserved in JSON payload
        food_null = {
            **_sample_food_features(),
            "recorded_condition_count": None,
            "condition_status_unknown": 1,
        }
        comp_null = {
            **_sample_compliance_features(),
            "previous_week_compliance": None,
            "weekly_compliance_change": None,
            "compliance_rolling_3weeks": None,
            "compliance_rolling_4weeks": None,
            "compliance_std_4weeks": None,
        }
        health_null = {
            **_sample_health_features(),
            "previous_quarter_bmi": None,
            "previous_quarter_compliance": None,
            "quarterly_bmi_difference": None,
            "quarterly_compliance_difference": None,
            "bmi_rolling_2quarters": None,
            "compliance_rolling_2quarters": None,
        }

        res_all = client.post(
            "/api/ai/research/predict/all",
            json={"override_features": {"food": food_null, "compliance": comp_null, "health": health_null}},
            headers=auth_headers,
        )
        assert res_all.status_code == 200
        path, body = forwarded[-1]
        assert path == "/predict/all"
        assert body["food"]["recorded_condition_count"] is None
        for k in (
            "previous_week_compliance",
            "weekly_compliance_change",
            "compliance_rolling_3weeks",
            "compliance_rolling_4weeks",
            "compliance_std_4weeks",
        ):
            assert body["compliance"][k] is None
        for k in (
            "previous_quarter_bmi",
            "previous_quarter_compliance",
            "quarterly_bmi_difference",
            "quarterly_compliance_difference",
            "bmi_rolling_2quarters",
            "compliance_rolling_2quarters",
        ):
            assert body["health"][k] is None

    def test_numeric_ranges_integer_and_positive_constraints(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return httpx.Response(200, json={"status": "SUCCESS", "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        invalid_cases = [
            # NUMERIC_RANGES violations
            ("/api/ai/research/predict/food", {**_sample_food_features(), "recorded_condition_count": 12}),
            ("/api/ai/research/predict/food", {**_sample_food_features(), "hour_sin": 1.2}),
            ("/api/ai/research/predict/food", {**_sample_food_features(), "hour_cos": -1.1}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "health_compliance_rate": 1.05}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "weekly_compliance_change": -1.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "month": 13}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "week_of_year": 0}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "compliance_rate": -0.01}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "quarter": 5}),
            # INTEGER_FEATURES violations
            ("/api/ai/research/predict/food", {**_sample_food_features(), "recorded_condition_count": 1.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "month": 6.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "week_of_year": 10.2}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "quarter": 2.5}),
            # POSITIVE_FEATURES violations
            ("/api/ai/research/predict/health", {**_sample_health_features(), "previous_quarter_bmi": 0}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "bmi_rolling_2quarters": -19.5}),
            # has_* binary indicator violation
            ("/api/ai/research/predict/food", {**_sample_food_features(), "has_hypertension": 2}),
        ]

        for endpoint, bad_features in invalid_cases:
            res = client.post(
                endpoint,
                json={"override_features": bad_features},
                headers=auth_headers,
            )
            assert res.status_code == 422, f"Expected 422 for {endpoint}"

        assert db_session.query(AiPrediction).count() == 0

    def test_food_prediction_parsed_ordering_labels_mocked(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        mock_preds = iter([1, 0])

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            pred = next(mock_preds)
            prob_1 = 0.82 if pred == 1 else 0.14
            return httpx.Response(
                200,
                json={
                    "status": "SUCCESS",
                    "model": "food_recommendation",
                    "prediction": pred,
                    "input_feature_count": 28,
                    "mode": "RESEARCH_ONLY",
                    "clinical_use_allowed": False,
                    "patient_consumption_allowed": False,
                    "class_probabilities": {"0": round(1.0 - prob_1, 4), "1": prob_1},
                    "interpretation": "Synthetic food ordering prediction. Not nutritional suitability.",
                },
            )

        _patch_ml_transport(monkeypatch, handler)

        res1 = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res1.status_code == 200
        body1 = res1.json()
        assert body1["parsed_food_result"]["prediction"] == 1
        assert body1["parsed_food_result"]["predicted_label"] == "ordered"
        assert body1["parsed_food_result"]["order_probability"] == pytest.approx(0.82)
        assert body1["parsed_food_result"]["clinical_use_allowed"] is False
        assert "not nutritional suitability" in body1["parsed_food_result"]["interpretation"].lower()

        res0 = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res0.status_code == 200
        body0 = res0.json()
        assert body0["parsed_food_result"]["prediction"] == 0
        assert body0["parsed_food_result"]["predicted_label"] == "not_ordered"
        assert body0["parsed_food_result"]["order_probability"] == pytest.approx(0.14)
        assert db_session.query(AiPrediction).count() == 2

    def test_food_prediction_missing_fields_and_invalid_response_format(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        responses = iter([
            httpx.Response(200, json={"status": "SUCCESS"}),  # missing prediction field
            httpx.Response(200, json=["unexpected-list"]),    # invalid response format
        ])

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return next(responses)

        _patch_ml_transport(monkeypatch, handler)

        res_missing = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_missing.status_code == 200
        assert res_missing.json()["parsed_food_result"] is None

        res_invalid = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_invalid.status_code == 502
        assert db_session.query(AiPrediction).count() == 1

    def test_categorical_metadata_validation_casing_unknowns_and_types(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        forwarded_payloads: list[dict] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            forwarded_payloads.append(json.loads(request.content.decode("utf-8")))
            return httpx.Response(200, json={"label": 1, "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        # 1. Invalid input type for categorical feature (int / list instead of str) -> 422
        bad_type = _sample_food_features()
        bad_type["allergies"] = ["eggs"]
        res_type = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": bad_type},
            headers=auth_headers,
        )
        assert res_type.status_code == 422
        assert "allergies" in res_type.json()["detail"]

        # 2. Missing required category -> 422
        missing_cat = _sample_food_features()
        del missing_cat["context_season"]
        res_missing = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": missing_cat},
            headers=auth_headers,
        )
        assert res_missing.status_code == 422
        assert "context_season" in res_missing.json()["detail"]

        # 3. Case-sensitive mismatch -> 422 (never silently lowercased)
        case_food = _sample_food_features()
        case_food["gender"] = "Female"
        res_case_food = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": case_food},
            headers=auth_headers,
        )
        assert res_case_food.status_code == 422
        assert "case-sensitive mismatch" in res_case_food.json()["detail"].lower()

        case_health = _sample_health_features()
        case_health["health_trend"] = "Improving"
        res_case_health = client.post(
            "/api/ai/research/predict/health",
            json={"override_features": case_health},
            headers=auth_headers,
        )
        assert res_case_health.status_code == 422
        assert "case-sensitive mismatch" in res_case_health.json()["detail"].lower()

        # 4. Unknown category strictly rejected with 422 (aligned with prediction.py)
        unknown_food = _sample_food_features()
        unknown_food["cuisine_type"] = "mediterranean"
        res_unknown = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": unknown_food},
            headers=auth_headers,
        )
        assert res_unknown.status_code == 422
        assert "unknown category" in res_unknown.json()["detail"].lower()

        unknown_health = _sample_health_features()
        unknown_health["health_trend"] = "rapidly_improving"
        res_unknown_health = client.post(
            "/api/ai/research/predict/health",
            json={"override_features": unknown_health},
            headers=auth_headers,
        )
        assert res_unknown_health.status_code == 422
        assert "unknown category" in res_unknown_health.json()["detail"].lower()
        assert len(forwarded_payloads) == 0

    def test_numeric_validation_nulls_types_and_documented_boundaries(
        self, client, db_session, sample_patient, auth_headers, monkeypatch
    ):
        # 1. Documented positive boundary on calculate_bmi()
        with pytest.raises(FeatureValidationError):
            calculate_bmi(0, 62.0)
        with pytest.raises(FeatureValidationError):
            calculate_bmi(165.0, -5.0)

        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return httpx.Response(200, json={"ok": True, "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        # 2. Invalid numeric types (bool / str) -> 422
        bool_age = _sample_food_features()
        bool_age["age"] = True
        assert (
            client.post(
                "/api/ai/research/predict/food",
                json={"override_features": bool_age},
                headers=auth_headers,
            ).status_code
            == 422
        )

        str_bmi = _sample_food_features()
        str_bmi["calculated_bmi"] = "22.77"
        assert (
            client.post(
                "/api/ai/research/predict/food",
                json={"override_features": str_bmi},
                headers=auth_headers,
            ).status_code
            == 422
        )

        bool_comp = _sample_compliance_features()
        bool_comp["health_compliance_rate"] = False
        assert (
            client.post(
                "/api/ai/research/predict/compliance",
                json={"override_features": bool_comp},
                headers=auth_headers,
            ).status_code
            == 422
        )

        # 3. Null numeric values -> 422
        for ep, payload in [
            ("/api/ai/research/predict/food", {**_sample_food_features(), "age": None}),
            (
                "/api/ai/research/predict/compliance",
                {**_sample_compliance_features(), "health_compliance_rate": None},
            ),
            (
                "/api/ai/research/predict/health",
                {**_sample_health_features(), "current_bmi": None},
            ),
        ]:
            assert (
                client.post(
                    ep,
                    json={"override_features": payload},
                    headers=auth_headers,
                ).status_code
                == 422
            )

        # 4. Documented boundary <= 0 for age and calculated_bmi -> 422
        zero_age = _sample_food_features()
        zero_age["age"] = 0
        assert (
            client.post(
                "/api/ai/research/predict/food",
                json={"override_features": zero_age},
                headers=auth_headers,
            ).status_code
            == 422
        )

        zero_bmi = _sample_food_features()
        zero_bmi["calculated_bmi"] = 0
        assert (
            client.post(
                "/api/ai/research/predict/food",
                json={"override_features": zero_bmi},
                headers=auth_headers,
            ).status_code
            == 422
        )

        assert db_session.query(AiPrediction).count() == 0

    def test_nullable_numeric_features_and_missing_condition_history(
        self, client, db_session, auth_headers, monkeypatch
    ):
        # 1. Unknown diagnosed_conditions -> recorded_condition_count is None, unknown flag is 1
        unknown_flags = extract_condition_flags(None)
        assert unknown_flags["recorded_condition_count"] is None
        assert unknown_flags["condition_status_unknown"] == 1
        assert unknown_flags["has_hypertension"] == 0

        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        forwarded: list[tuple[str, dict]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            forwarded.append((request.url.path, json.loads(request.content.decode("utf-8"))))
            return httpx.Response(200, json={"status": "SUCCESS", "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        # 2. All 12 NULLABLE_NUMERIC_FEATURES accepted as None and preserved in JSON payload
        food_null = {
            **_sample_food_features(),
            "recorded_condition_count": None,
            "condition_status_unknown": 1,
        }
        comp_null = {
            **_sample_compliance_features(),
            "previous_week_compliance": None,
            "weekly_compliance_change": None,
            "compliance_rolling_3weeks": None,
            "compliance_rolling_4weeks": None,
            "compliance_std_4weeks": None,
        }
        health_null = {
            **_sample_health_features(),
            "previous_quarter_bmi": None,
            "previous_quarter_compliance": None,
            "quarterly_bmi_difference": None,
            "quarterly_compliance_difference": None,
            "bmi_rolling_2quarters": None,
            "compliance_rolling_2quarters": None,
        }

        res_all = client.post(
            "/api/ai/research/predict/all",
            json={"override_features": {"food": food_null, "compliance": comp_null, "health": health_null}},
            headers=auth_headers,
        )
        assert res_all.status_code == 200
        path, body = forwarded[-1]
        assert path == "/predict/all"
        assert body["food"]["recorded_condition_count"] is None
        for k in (
            "previous_week_compliance",
            "weekly_compliance_change",
            "compliance_rolling_3weeks",
            "compliance_rolling_4weeks",
            "compliance_std_4weeks",
        ):
            assert body["compliance"][k] is None
        for k in (
            "previous_quarter_bmi",
            "previous_quarter_compliance",
            "quarterly_bmi_difference",
            "quarterly_compliance_difference",
            "bmi_rolling_2quarters",
            "compliance_rolling_2quarters",
        ):
            assert body["health"][k] is None

    def test_numeric_ranges_integer_and_positive_constraints(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return httpx.Response(200, json={"status": "SUCCESS", "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        invalid_cases = [
            # NUMERIC_RANGES violations
            ("/api/ai/research/predict/food", {**_sample_food_features(), "recorded_condition_count": 12}),
            ("/api/ai/research/predict/food", {**_sample_food_features(), "hour_sin": 1.2}),
            ("/api/ai/research/predict/food", {**_sample_food_features(), "hour_cos": -1.1}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "health_compliance_rate": 1.05}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "weekly_compliance_change": -1.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "month": 13}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "week_of_year": 0}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "compliance_rate": -0.01}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "quarter": 5}),
            # INTEGER_FEATURES violations
            ("/api/ai/research/predict/food", {**_sample_food_features(), "recorded_condition_count": 1.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "month": 6.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "week_of_year": 10.2}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "quarter": 2.5}),
            # POSITIVE_FEATURES violations
            ("/api/ai/research/predict/health", {**_sample_health_features(), "previous_quarter_bmi": 0}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "bmi_rolling_2quarters": -19.5}),
            # has_* binary indicator violation
            ("/api/ai/research/predict/food", {**_sample_food_features(), "has_hypertension": 2}),
        ]

        for endpoint, bad_features in invalid_cases:
            res = client.post(
                endpoint,
                json={"override_features": bad_features},
                headers=auth_headers,
            )
            assert res.status_code == 422, f"Expected 422 for {endpoint}"

        assert db_session.query(AiPrediction).count() == 0

    def test_food_prediction_parsed_ordering_labels_mocked(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        mock_preds = iter([1, 0])

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            pred = next(mock_preds)
            prob_1 = 0.82 if pred == 1 else 0.14
            return httpx.Response(
                200,
                json={
                    "status": "SUCCESS",
                    "model": "food_recommendation",
                    "prediction": pred,
                    "input_feature_count": 28,
                    "mode": "RESEARCH_ONLY",
                    "clinical_use_allowed": False,
                    "patient_consumption_allowed": False,
                    "class_probabilities": {"0": round(1.0 - prob_1, 4), "1": prob_1},
                    "interpretation": "Synthetic food ordering prediction. Not nutritional suitability.",
                },
            )

        _patch_ml_transport(monkeypatch, handler)

        res1 = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res1.status_code == 200
        body1 = res1.json()
        assert body1["parsed_food_result"]["prediction"] == 1
        assert body1["parsed_food_result"]["predicted_label"] == "ordered"
        assert body1["parsed_food_result"]["order_probability"] == pytest.approx(0.82)
        assert body1["parsed_food_result"]["clinical_use_allowed"] is False
        assert "not nutritional suitability" in body1["parsed_food_result"]["interpretation"].lower()

        res0 = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res0.status_code == 200
        body0 = res0.json()
        assert body0["parsed_food_result"]["prediction"] == 0
        assert body0["parsed_food_result"]["predicted_label"] == "not_ordered"
        assert body0["parsed_food_result"]["order_probability"] == pytest.approx(0.14)
        assert db_session.query(AiPrediction).count() == 2

    def test_food_prediction_missing_fields_and_invalid_response_format(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        responses = iter([
            httpx.Response(200, json={"status": "SUCCESS"}),  # missing prediction field
            httpx.Response(200, json=["unexpected-list"]),    # invalid response format
        ])

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return next(responses)

        _patch_ml_transport(monkeypatch, handler)

        res_missing = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_missing.status_code == 200
        assert res_missing.json()["parsed_food_result"] is None

        res_invalid = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_invalid.status_code == 502
        assert db_session.query(AiPrediction).count() == 1

        # Case 2: Backend enabled, but ML server /safety says research_predictions_enabled=False -> 503
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(
                    200,
                    json={"mode": "RESEARCH_ONLY", "research_predictions_enabled": False},
                )
            raise AssertionError("Predict endpoint must not be called when safety disables inference")

        _patch_ml_transport(monkeypatch, handler)

        res2 = client.post(
            "/api/ai/research/predict/all",
            json={"override_features": _sample_all_features()},
            headers=auth_headers,
        )
        assert res2.status_code == 503
        assert db_session.query(AiPrediction).count() == 0

    def test_nullable_numeric_features_and_missing_condition_history(
        self, client, db_session, auth_headers, monkeypatch
    ):
        # 1. Unknown diagnosed_conditions -> recorded_condition_count is None, unknown flag is 1
        unknown_flags = extract_condition_flags(None)
        assert unknown_flags["recorded_condition_count"] is None
        assert unknown_flags["condition_status_unknown"] == 1
        assert unknown_flags["has_hypertension"] == 0

        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        forwarded: list[tuple[str, dict]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            forwarded.append((request.url.path, json.loads(request.content.decode("utf-8"))))
            return httpx.Response(200, json={"status": "SUCCESS", "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        # 2. All 12 NULLABLE_NUMERIC_FEATURES accepted as None and preserved in JSON payload
        food_null = {
            **_sample_food_features(),
            "recorded_condition_count": None,
            "condition_status_unknown": 1,
        }
        comp_null = {
            **_sample_compliance_features(),
            "previous_week_compliance": None,
            "weekly_compliance_change": None,
            "compliance_rolling_3weeks": None,
            "compliance_rolling_4weeks": None,
            "compliance_std_4weeks": None,
        }
        health_null = {
            **_sample_health_features(),
            "previous_quarter_bmi": None,
            "previous_quarter_compliance": None,
            "quarterly_bmi_difference": None,
            "quarterly_compliance_difference": None,
            "bmi_rolling_2quarters": None,
            "compliance_rolling_2quarters": None,
        }

        res_all = client.post(
            "/api/ai/research/predict/all",
            json={"override_features": {"food": food_null, "compliance": comp_null, "health": health_null}},
            headers=auth_headers,
        )
        assert res_all.status_code == 200
        path, body = forwarded[-1]
        assert path == "/predict/all"
        assert body["food"]["recorded_condition_count"] is None
        for k in (
            "previous_week_compliance",
            "weekly_compliance_change",
            "compliance_rolling_3weeks",
            "compliance_rolling_4weeks",
            "compliance_std_4weeks",
        ):
            assert body["compliance"][k] is None
        for k in (
            "previous_quarter_bmi",
            "previous_quarter_compliance",
            "quarterly_bmi_difference",
            "quarterly_compliance_difference",
            "bmi_rolling_2quarters",
            "compliance_rolling_2quarters",
        ):
            assert body["health"][k] is None

    def test_numeric_ranges_integer_and_positive_constraints(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return httpx.Response(200, json={"status": "SUCCESS", "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        invalid_cases = [
            # NUMERIC_RANGES violations
            ("/api/ai/research/predict/food", {**_sample_food_features(), "recorded_condition_count": 12}),
            ("/api/ai/research/predict/food", {**_sample_food_features(), "hour_sin": 1.2}),
            ("/api/ai/research/predict/food", {**_sample_food_features(), "hour_cos": -1.1}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "health_compliance_rate": 1.05}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "weekly_compliance_change": -1.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "month": 13}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "week_of_year": 0}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "compliance_rate": -0.01}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "quarter": 5}),
            # INTEGER_FEATURES violations
            ("/api/ai/research/predict/food", {**_sample_food_features(), "recorded_condition_count": 1.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "month": 6.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "week_of_year": 10.2}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "quarter": 2.5}),
            # POSITIVE_FEATURES violations
            ("/api/ai/research/predict/health", {**_sample_health_features(), "previous_quarter_bmi": 0}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "bmi_rolling_2quarters": -19.5}),
            # has_* binary indicator violation
            ("/api/ai/research/predict/food", {**_sample_food_features(), "has_hypertension": 2}),
        ]

        for endpoint, bad_features in invalid_cases:
            res = client.post(
                endpoint,
                json={"override_features": bad_features},
                headers=auth_headers,
            )
            assert res.status_code == 422, f"Expected 422 for {endpoint}"

        assert db_session.query(AiPrediction).count() == 0

    def test_food_prediction_parsed_ordering_labels_mocked(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        mock_preds = iter([1, 0])

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            pred = next(mock_preds)
            prob_1 = 0.82 if pred == 1 else 0.14
            return httpx.Response(
                200,
                json={
                    "status": "SUCCESS",
                    "model": "food_recommendation",
                    "prediction": pred,
                    "input_feature_count": 28,
                    "mode": "RESEARCH_ONLY",
                    "clinical_use_allowed": False,
                    "patient_consumption_allowed": False,
                    "class_probabilities": {"0": round(1.0 - prob_1, 4), "1": prob_1},
                    "interpretation": "Synthetic food ordering prediction. Not nutritional suitability.",
                },
            )

        _patch_ml_transport(monkeypatch, handler)

        res1 = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res1.status_code == 200
        body1 = res1.json()
        assert body1["parsed_food_result"]["prediction"] == 1
        assert body1["parsed_food_result"]["predicted_label"] == "ordered"
        assert body1["parsed_food_result"]["order_probability"] == pytest.approx(0.82)
        assert body1["parsed_food_result"]["clinical_use_allowed"] is False
        assert "not nutritional suitability" in body1["parsed_food_result"]["interpretation"].lower()

        res0 = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res0.status_code == 200
        body0 = res0.json()
        assert body0["parsed_food_result"]["prediction"] == 0
        assert body0["parsed_food_result"]["predicted_label"] == "not_ordered"
        assert body0["parsed_food_result"]["order_probability"] == pytest.approx(0.14)
        assert db_session.query(AiPrediction).count() == 2

    def test_food_prediction_missing_fields_and_invalid_response_format(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        responses = iter([
            httpx.Response(200, json={"status": "SUCCESS"}),  # missing prediction field
            httpx.Response(200, json=["unexpected-list"]),    # invalid response format
        ])

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return next(responses)

        _patch_ml_transport(monkeypatch, handler)

        res_missing = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_missing.status_code == 200
        assert res_missing.json()["parsed_food_result"] is None

        res_invalid = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_invalid.status_code == 502
        assert db_session.query(AiPrediction).count() == 1

    def test_valid_feature_construction_and_invalid_feature_types(
        self, client, db_session, sample_patient, auth_headers, monkeypatch
    ):
        hs, ds = _seed_patient_surveys(db_session, sample_patient.id)
        hs.diagnosed_conditions = ["Hypertension", "Type 2 Diabetes"]
        db_session.commit()

        assert calculate_bmi(165.0, 62.0) == 22.77
        flags = extract_condition_flags(hs.diagnosed_conditions)
        assert flags["recorded_condition_count"] == 2
        assert flags["condition_status_unknown"] == 0
        assert flags["has_hypertension"] == 1
        assert flags["has_type2_diabetes"] == 1
        assert flags["has_anemia"] == 0

        food_extra = {
            "hour_sin": 0.5,
            "hour_cos": 0.866,
            "fitness_goal": "maintain",
            "cuisine_preferences": "{'bengali': 0.41, 'north_indian': 0.54, 'biryani': 0.42}",
            "dish_name": "khichdi",
            "cuisine_type": "north_indian",
            "context_time_of_day": "12",
            "context_day": "0",
            "context_season": "winter",
        }
        built_food = build_food_features(hs, ds, extra_features=food_extra)
        assert tuple(built_food.keys()) == FOOD_FEATURE_NAMES
        assert built_food["calculated_bmi"] == 22.77
        assert built_food["has_hypertension"] == 1

        comp_extra = _sample_compliance_features()
        built_comp = build_compliance_features(hs, ds, extra_features=comp_extra)
        assert tuple(built_comp.keys()) == COMPLIANCE_FEATURE_NAMES

        health_extra = {k: v for k, v in _sample_health_features().items() if k != "current_bmi"}
        built_health = build_health_features(hs, ds, extra_features=health_extra)
        assert tuple(built_health.keys()) == HEALTH_FEATURE_NAMES
        assert built_health["current_bmi"] == 22.77

        built_all = build_all_features(
            hs,
            ds,
            extra_features={"food": food_extra, "compliance": comp_extra, "health": health_extra},
        )
        assert set(built_all.keys()) == {"food", "compliance", "health"}

        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            raise AssertionError("ML predict must not be called on invalid feature types")

        _patch_ml_transport(monkeypatch, handler)

        bad_comp = _sample_compliance_features()
        bad_comp["health_compliance_rate"] = "high"
        res_comp = client.post(
            "/api/ai/research/predict/compliance",
            json={"override_features": bad_comp},
            headers=auth_headers,
        )
        assert res_comp.status_code == 422
        assert "health_compliance_rate" in res_comp.json()["detail"]

        bad_health = _sample_health_features()
        bad_health["current_bmi"] = "normal"
        res_health = client.post(
            "/api/ai/research/predict/health",
            json={"override_features": bad_health},
            headers=auth_headers,
        )
        assert res_health.status_code == 422
        assert "current_bmi" in res_health.json()["detail"]
        assert db_session.query(AiPrediction).count() == 0

    def test_nullable_numeric_features_and_missing_condition_history(
        self, client, db_session, auth_headers, monkeypatch
    ):
        # 1. Unknown diagnosed_conditions -> recorded_condition_count is None, unknown flag is 1
        unknown_flags = extract_condition_flags(None)
        assert unknown_flags["recorded_condition_count"] is None
        assert unknown_flags["condition_status_unknown"] == 1
        assert unknown_flags["has_hypertension"] == 0

        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        forwarded: list[tuple[str, dict]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            forwarded.append((request.url.path, json.loads(request.content.decode("utf-8"))))
            return httpx.Response(200, json={"status": "SUCCESS", "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        # 2. All 12 NULLABLE_NUMERIC_FEATURES accepted as None and preserved in JSON payload
        food_null = {
            **_sample_food_features(),
            "recorded_condition_count": None,
            "condition_status_unknown": 1,
        }
        comp_null = {
            **_sample_compliance_features(),
            "previous_week_compliance": None,
            "weekly_compliance_change": None,
            "compliance_rolling_3weeks": None,
            "compliance_rolling_4weeks": None,
            "compliance_std_4weeks": None,
        }
        health_null = {
            **_sample_health_features(),
            "previous_quarter_bmi": None,
            "previous_quarter_compliance": None,
            "quarterly_bmi_difference": None,
            "quarterly_compliance_difference": None,
            "bmi_rolling_2quarters": None,
            "compliance_rolling_2quarters": None,
        }

        res_all = client.post(
            "/api/ai/research/predict/all",
            json={"override_features": {"food": food_null, "compliance": comp_null, "health": health_null}},
            headers=auth_headers,
        )
        assert res_all.status_code == 200
        path, body = forwarded[-1]
        assert path == "/predict/all"
        assert body["food"]["recorded_condition_count"] is None
        for k in (
            "previous_week_compliance",
            "weekly_compliance_change",
            "compliance_rolling_3weeks",
            "compliance_rolling_4weeks",
            "compliance_std_4weeks",
        ):
            assert body["compliance"][k] is None
        for k in (
            "previous_quarter_bmi",
            "previous_quarter_compliance",
            "quarterly_bmi_difference",
            "quarterly_compliance_difference",
            "bmi_rolling_2quarters",
            "compliance_rolling_2quarters",
        ):
            assert body["health"][k] is None

    def test_numeric_ranges_integer_and_positive_constraints(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return httpx.Response(200, json={"status": "SUCCESS", "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        invalid_cases = [
            # NUMERIC_RANGES violations
            ("/api/ai/research/predict/food", {**_sample_food_features(), "recorded_condition_count": 12}),
            ("/api/ai/research/predict/food", {**_sample_food_features(), "hour_sin": 1.2}),
            ("/api/ai/research/predict/food", {**_sample_food_features(), "hour_cos": -1.1}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "health_compliance_rate": 1.05}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "weekly_compliance_change": -1.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "month": 13}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "week_of_year": 0}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "compliance_rate": -0.01}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "quarter": 5}),
            # INTEGER_FEATURES violations
            ("/api/ai/research/predict/food", {**_sample_food_features(), "recorded_condition_count": 1.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "month": 6.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "week_of_year": 10.2}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "quarter": 2.5}),
            # POSITIVE_FEATURES violations
            ("/api/ai/research/predict/health", {**_sample_health_features(), "previous_quarter_bmi": 0}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "bmi_rolling_2quarters": -19.5}),
            # has_* binary indicator violation
            ("/api/ai/research/predict/food", {**_sample_food_features(), "has_hypertension": 2}),
        ]

        for endpoint, bad_features in invalid_cases:
            res = client.post(
                endpoint,
                json={"override_features": bad_features},
                headers=auth_headers,
            )
            assert res.status_code == 422, f"Expected 422 for {endpoint}"

        assert db_session.query(AiPrediction).count() == 0

    def test_food_prediction_parsed_ordering_labels_mocked(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        mock_preds = iter([1, 0])

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            pred = next(mock_preds)
            prob_1 = 0.82 if pred == 1 else 0.14
            return httpx.Response(
                200,
                json={
                    "status": "SUCCESS",
                    "model": "food_recommendation",
                    "prediction": pred,
                    "input_feature_count": 28,
                    "mode": "RESEARCH_ONLY",
                    "clinical_use_allowed": False,
                    "patient_consumption_allowed": False,
                    "class_probabilities": {"0": round(1.0 - prob_1, 4), "1": prob_1},
                    "interpretation": "Synthetic food ordering prediction. Not nutritional suitability.",
                },
            )

        _patch_ml_transport(monkeypatch, handler)

        res1 = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res1.status_code == 200
        body1 = res1.json()
        assert body1["parsed_food_result"]["prediction"] == 1
        assert body1["parsed_food_result"]["predicted_label"] == "ordered"
        assert body1["parsed_food_result"]["order_probability"] == pytest.approx(0.82)
        assert body1["parsed_food_result"]["clinical_use_allowed"] is False
        assert "not nutritional suitability" in body1["parsed_food_result"]["interpretation"].lower()

        res0 = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res0.status_code == 200
        body0 = res0.json()
        assert body0["parsed_food_result"]["prediction"] == 0
        assert body0["parsed_food_result"]["predicted_label"] == "not_ordered"
        assert body0["parsed_food_result"]["order_probability"] == pytest.approx(0.14)
        assert db_session.query(AiPrediction).count() == 2

    def test_food_prediction_missing_fields_and_invalid_response_format(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        responses = iter([
            httpx.Response(200, json={"status": "SUCCESS"}),  # missing prediction field
            httpx.Response(200, json=["unexpected-list"]),    # invalid response format
        ])

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return next(responses)

        _patch_ml_transport(monkeypatch, handler)

        res_missing = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_missing.status_code == 200
        assert res_missing.json()["parsed_food_result"] is None

        res_invalid = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_invalid.status_code == 502
        assert db_session.query(AiPrediction).count() == 1

    def test_categorical_metadata_validation_casing_unknowns_and_types(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        forwarded_payloads: list[dict] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            forwarded_payloads.append(json.loads(request.content.decode("utf-8")))
            return httpx.Response(200, json={"label": 1, "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        # 1. Invalid input type for categorical feature (int / list instead of str) -> 422
        bad_type = _sample_food_features()
        bad_type["allergies"] = ["eggs"]
        res_type = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": bad_type},
            headers=auth_headers,
        )
        assert res_type.status_code == 422
        assert "allergies" in res_type.json()["detail"]

        # 2. Missing required category -> 422
        missing_cat = _sample_food_features()
        del missing_cat["context_season"]
        res_missing = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": missing_cat},
            headers=auth_headers,
        )
        assert res_missing.status_code == 422
        assert "context_season" in res_missing.json()["detail"]

        # 3. Case-sensitive mismatch -> 422 (never silently lowercased)
        case_food = _sample_food_features()
        case_food["gender"] = "Female"
        res_case_food = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": case_food},
            headers=auth_headers,
        )
        assert res_case_food.status_code == 422
        assert "case-sensitive mismatch" in res_case_food.json()["detail"].lower()

        case_health = _sample_health_features()
        case_health["health_trend"] = "Improving"
        res_case_health = client.post(
            "/api/ai/research/predict/health",
            json={"override_features": case_health},
            headers=auth_headers,
        )
        assert res_case_health.status_code == 422
        assert "case-sensitive mismatch" in res_case_health.json()["detail"].lower()

        # 4. Unknown category strictly rejected with 422 (aligned with prediction.py)
        unknown_food = _sample_food_features()
        unknown_food["cuisine_type"] = "mediterranean"
        res_unknown = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": unknown_food},
            headers=auth_headers,
        )
        assert res_unknown.status_code == 422
        assert "unknown category" in res_unknown.json()["detail"].lower()

        unknown_health = _sample_health_features()
        unknown_health["health_trend"] = "rapidly_improving"
        res_unknown_health = client.post(
            "/api/ai/research/predict/health",
            json={"override_features": unknown_health},
            headers=auth_headers,
        )
        assert res_unknown_health.status_code == 422
        assert "unknown category" in res_unknown_health.json()["detail"].lower()
        assert len(forwarded_payloads) == 0

    def test_numeric_validation_nulls_types_and_documented_boundaries(
        self, client, db_session, sample_patient, auth_headers, monkeypatch
    ):
        # 1. Documented positive boundary on calculate_bmi()
        with pytest.raises(FeatureValidationError):
            calculate_bmi(0, 62.0)
        with pytest.raises(FeatureValidationError):
            calculate_bmi(165.0, -5.0)

        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return httpx.Response(200, json={"ok": True, "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        # 2. Invalid numeric types (bool / str) -> 422
        bool_age = _sample_food_features()
        bool_age["age"] = True
        assert (
            client.post(
                "/api/ai/research/predict/food",
                json={"override_features": bool_age},
                headers=auth_headers,
            ).status_code
            == 422
        )

        str_bmi = _sample_food_features()
        str_bmi["calculated_bmi"] = "22.77"
        assert (
            client.post(
                "/api/ai/research/predict/food",
                json={"override_features": str_bmi},
                headers=auth_headers,
            ).status_code
            == 422
        )

        bool_comp = _sample_compliance_features()
        bool_comp["health_compliance_rate"] = False
        assert (
            client.post(
                "/api/ai/research/predict/compliance",
                json={"override_features": bool_comp},
                headers=auth_headers,
            ).status_code
            == 422
        )

        # 3. Null numeric values -> 422
        for ep, payload in [
            ("/api/ai/research/predict/food", {**_sample_food_features(), "age": None}),
            (
                "/api/ai/research/predict/compliance",
                {**_sample_compliance_features(), "health_compliance_rate": None},
            ),
            (
                "/api/ai/research/predict/health",
                {**_sample_health_features(), "current_bmi": None},
            ),
        ]:
            assert (
                client.post(
                    ep,
                    json={"override_features": payload},
                    headers=auth_headers,
                ).status_code
                == 422
            )

        # 4. Documented boundary <= 0 for age and calculated_bmi -> 422
        zero_age = _sample_food_features()
        zero_age["age"] = 0
        assert (
            client.post(
                "/api/ai/research/predict/food",
                json={"override_features": zero_age},
                headers=auth_headers,
            ).status_code
            == 422
        )

        zero_bmi = _sample_food_features()
        zero_bmi["calculated_bmi"] = 0
        assert (
            client.post(
                "/api/ai/research/predict/food",
                json={"override_features": zero_bmi},
                headers=auth_headers,
            ).status_code
            == 422
        )

        assert db_session.query(AiPrediction).count() == 0

    def test_nullable_numeric_features_and_missing_condition_history(
        self, client, db_session, auth_headers, monkeypatch
    ):
        # 1. Unknown diagnosed_conditions -> recorded_condition_count is None, unknown flag is 1
        unknown_flags = extract_condition_flags(None)
        assert unknown_flags["recorded_condition_count"] is None
        assert unknown_flags["condition_status_unknown"] == 1
        assert unknown_flags["has_hypertension"] == 0

        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        forwarded: list[tuple[str, dict]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            forwarded.append((request.url.path, json.loads(request.content.decode("utf-8"))))
            return httpx.Response(200, json={"status": "SUCCESS", "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        # 2. All 12 NULLABLE_NUMERIC_FEATURES accepted as None and preserved in JSON payload
        food_null = {
            **_sample_food_features(),
            "recorded_condition_count": None,
            "condition_status_unknown": 1,
        }
        comp_null = {
            **_sample_compliance_features(),
            "previous_week_compliance": None,
            "weekly_compliance_change": None,
            "compliance_rolling_3weeks": None,
            "compliance_rolling_4weeks": None,
            "compliance_std_4weeks": None,
        }
        health_null = {
            **_sample_health_features(),
            "previous_quarter_bmi": None,
            "previous_quarter_compliance": None,
            "quarterly_bmi_difference": None,
            "quarterly_compliance_difference": None,
            "bmi_rolling_2quarters": None,
            "compliance_rolling_2quarters": None,
        }

        res_all = client.post(
            "/api/ai/research/predict/all",
            json={"override_features": {"food": food_null, "compliance": comp_null, "health": health_null}},
            headers=auth_headers,
        )
        assert res_all.status_code == 200
        path, body = forwarded[-1]
        assert path == "/predict/all"
        assert body["food"]["recorded_condition_count"] is None
        for k in (
            "previous_week_compliance",
            "weekly_compliance_change",
            "compliance_rolling_3weeks",
            "compliance_rolling_4weeks",
            "compliance_std_4weeks",
        ):
            assert body["compliance"][k] is None
        for k in (
            "previous_quarter_bmi",
            "previous_quarter_compliance",
            "quarterly_bmi_difference",
            "quarterly_compliance_difference",
            "bmi_rolling_2quarters",
            "compliance_rolling_2quarters",
        ):
            assert body["health"][k] is None

    def test_numeric_ranges_integer_and_positive_constraints(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return httpx.Response(200, json={"status": "SUCCESS", "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        invalid_cases = [
            # NUMERIC_RANGES violations
            ("/api/ai/research/predict/food", {**_sample_food_features(), "recorded_condition_count": 12}),
            ("/api/ai/research/predict/food", {**_sample_food_features(), "hour_sin": 1.2}),
            ("/api/ai/research/predict/food", {**_sample_food_features(), "hour_cos": -1.1}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "health_compliance_rate": 1.05}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "weekly_compliance_change": -1.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "month": 13}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "week_of_year": 0}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "compliance_rate": -0.01}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "quarter": 5}),
            # INTEGER_FEATURES violations
            ("/api/ai/research/predict/food", {**_sample_food_features(), "recorded_condition_count": 1.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "month": 6.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "week_of_year": 10.2}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "quarter": 2.5}),
            # POSITIVE_FEATURES violations
            ("/api/ai/research/predict/health", {**_sample_health_features(), "previous_quarter_bmi": 0}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "bmi_rolling_2quarters": -19.5}),
            # has_* binary indicator violation
            ("/api/ai/research/predict/food", {**_sample_food_features(), "has_hypertension": 2}),
        ]

        for endpoint, bad_features in invalid_cases:
            res = client.post(
                endpoint,
                json={"override_features": bad_features},
                headers=auth_headers,
            )
            assert res.status_code == 422, f"Expected 422 for {endpoint}"

        assert db_session.query(AiPrediction).count() == 0

    def test_food_prediction_parsed_ordering_labels_mocked(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        mock_preds = iter([1, 0])

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            pred = next(mock_preds)
            prob_1 = 0.82 if pred == 1 else 0.14
            return httpx.Response(
                200,
                json={
                    "status": "SUCCESS",
                    "model": "food_recommendation",
                    "prediction": pred,
                    "input_feature_count": 28,
                    "mode": "RESEARCH_ONLY",
                    "clinical_use_allowed": False,
                    "patient_consumption_allowed": False,
                    "class_probabilities": {"0": round(1.0 - prob_1, 4), "1": prob_1},
                    "interpretation": "Synthetic food ordering prediction. Not nutritional suitability.",
                },
            )

        _patch_ml_transport(monkeypatch, handler)

        res1 = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res1.status_code == 200
        body1 = res1.json()
        assert body1["parsed_food_result"]["prediction"] == 1
        assert body1["parsed_food_result"]["predicted_label"] == "ordered"
        assert body1["parsed_food_result"]["order_probability"] == pytest.approx(0.82)
        assert body1["parsed_food_result"]["clinical_use_allowed"] is False
        assert "not nutritional suitability" in body1["parsed_food_result"]["interpretation"].lower()

        res0 = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res0.status_code == 200
        body0 = res0.json()
        assert body0["parsed_food_result"]["prediction"] == 0
        assert body0["parsed_food_result"]["predicted_label"] == "not_ordered"
        assert body0["parsed_food_result"]["order_probability"] == pytest.approx(0.14)
        assert db_session.query(AiPrediction).count() == 2

    def test_food_prediction_missing_fields_and_invalid_response_format(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        responses = iter([
            httpx.Response(200, json={"status": "SUCCESS"}),  # missing prediction field
            httpx.Response(200, json=["unexpected-list"]),    # invalid response format
        ])

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return next(responses)

        _patch_ml_transport(monkeypatch, handler)

        res_missing = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_missing.status_code == 200
        assert res_missing.json()["parsed_food_result"] is None

        res_invalid = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_invalid.status_code == 502
        assert db_session.query(AiPrediction).count() == 1

    def test_successful_mocked_research_predictions_for_all_four_endpoints(
        self, client, db_session, sample_patient, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        seen_bodies: dict[str, dict] = {}

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(
                    200,
                    json={
                        "mode": "RESEARCH_ONLY",
                        "research_predictions_enabled": True,
                        "message": "Research prototype only.",
                    },
                )
            seen_bodies[request.url.path] = json.loads(request.content.decode("utf-8"))
            if request.url.path == "/predict/food":
                return httpx.Response(200, json={"label": "Balanced", "model_version": "1.0"})
            if request.url.path == "/predict/compliance":
                return httpx.Response(200, json={"score": 0.85, "model_version": "1.0"})
            if request.url.path == "/predict/health":
                return httpx.Response(200, json={"trend": "Stable", "model_version": "1.0"})
            if request.url.path == "/predict/all":
                return httpx.Response(200, json={"summary": "All ok", "model_version": "1.0"})
            return httpx.Response(404)

        _patch_ml_transport(monkeypatch, handler)

        cases = [
            ("/api/ai/research/predict/food", "/predict/food", "food_recommendation", _sample_food_features()),
            ("/api/ai/research/predict/compliance", "/predict/compliance", "dietary_compliance", _sample_compliance_features()),
            ("/api/ai/research/predict/health", "/predict/health", "health_trend", _sample_health_features()),
            ("/api/ai/research/predict/all", "/predict/all", "combined_all", _sample_all_features()),
        ]
        for ep, ml_path, expected_model, feats in cases:
            res = client.post(
                ep,
                json={"synthetic_data": True, "override_features": feats},
                headers=auth_headers,
            )
            assert res.status_code == 200
            body = res.json()
            assert body["patient_id"] == str(sample_patient.id)
            assert body["model_name"] == expected_model
            assert body["research_only"] is True
            assert body["prediction_status"] == "success"
            assert seen_bodies[ml_path]["synthetic_data"] is True

        assert len(seen_bodies["/predict/food"]["features"]) == len(FOOD_FEATURE_NAMES) == 28
        assert len(seen_bodies["/predict/compliance"]["features"]) == len(COMPLIANCE_FEATURE_NAMES) == 8
        assert len(seen_bodies["/predict/health"]["features"]) == len(HEALTH_FEATURE_NAMES) == 14
        assert set(seen_bodies["/predict/all"].keys()) == {"synthetic_data", "food", "compliance", "health"}
        assert db_session.query(AiPrediction).filter(AiPrediction.patient_id == sample_patient.id).count() == 4

    def test_missing_feature_and_invalid_categorical_and_missing_history_return_422(
        self, client, db_session, sample_patient, auth_headers, monkeypatch
    ):
        hs, ds = _seed_patient_surveys(db_session, sample_patient.id)
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            raise AssertionError("ML predict must not be called on validation errors")

        _patch_ml_transport(monkeypatch, handler)

        # 1. Missing feature in synthetic payload
        incomplete_food = _sample_food_features()
        del incomplete_food["dish_name"]
        res_missing = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": incomplete_food},
            headers=auth_headers,
        )
        assert res_missing.status_code == 422
        assert "dish_name" in res_missing.json()["detail"]

        # 2. Invalid categorical value (empty string / non-binary condition flag)
        bad_cat = _sample_food_features()
        bad_cat["gender"] = "   "
        res_cat = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": bad_cat},
            headers=auth_headers,
        )
        assert res_cat.status_code == 422
        assert "gender" in res_cat.json()["detail"]

        bad_flag = _sample_food_features()
        bad_flag["has_hypertension"] = 2
        res_flag = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": bad_flag},
            headers=auth_headers,
        )
        assert res_flag.status_code == 422

        # 3. Missing historical data in feature_engineering builders
        with pytest.raises(FeatureValidationError) as exc_food:
            build_food_features(hs, ds)
        assert "fitness_goal" in exc_food.value.missing_fields
        assert "dish_name" in exc_food.value.missing_fields

        with pytest.raises(FeatureValidationError) as exc_comp:
            build_compliance_features(hs, ds)
        assert "health_compliance_rate" in exc_comp.value.missing_fields

        with pytest.raises(FeatureValidationError) as exc_health:
            build_health_features(hs, ds)
        assert "previous_quarter_bmi" in exc_health.value.missing_fields

        # 4. Real patient survey forwarding blocked (synthetic_data=False or omitted override_features)
        res_real = client.post(
            "/api/ai/research/predict/compliance",
            json={},
            headers=auth_headers,
        )
        assert res_real.status_code == 422

        res_non_synth = client.post(
            "/api/ai/research/predict/food",
            json={"synthetic_data": False, "override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_non_synth.status_code == 422
        assert db_session.query(AiPrediction).count() == 0

    def test_nullable_numeric_features_and_missing_condition_history(
        self, client, db_session, auth_headers, monkeypatch
    ):
        # 1. Unknown diagnosed_conditions -> recorded_condition_count is None, unknown flag is 1
        unknown_flags = extract_condition_flags(None)
        assert unknown_flags["recorded_condition_count"] is None
        assert unknown_flags["condition_status_unknown"] == 1
        assert unknown_flags["has_hypertension"] == 0

        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        forwarded: list[tuple[str, dict]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            forwarded.append((request.url.path, json.loads(request.content.decode("utf-8"))))
            return httpx.Response(200, json={"status": "SUCCESS", "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        # 2. All 12 NULLABLE_NUMERIC_FEATURES accepted as None and preserved in JSON payload
        food_null = {
            **_sample_food_features(),
            "recorded_condition_count": None,
            "condition_status_unknown": 1,
        }
        comp_null = {
            **_sample_compliance_features(),
            "previous_week_compliance": None,
            "weekly_compliance_change": None,
            "compliance_rolling_3weeks": None,
            "compliance_rolling_4weeks": None,
            "compliance_std_4weeks": None,
        }
        health_null = {
            **_sample_health_features(),
            "previous_quarter_bmi": None,
            "previous_quarter_compliance": None,
            "quarterly_bmi_difference": None,
            "quarterly_compliance_difference": None,
            "bmi_rolling_2quarters": None,
            "compliance_rolling_2quarters": None,
        }

        res_all = client.post(
            "/api/ai/research/predict/all",
            json={"override_features": {"food": food_null, "compliance": comp_null, "health": health_null}},
            headers=auth_headers,
        )
        assert res_all.status_code == 200
        path, body = forwarded[-1]
        assert path == "/predict/all"
        assert body["food"]["recorded_condition_count"] is None
        for k in (
            "previous_week_compliance",
            "weekly_compliance_change",
            "compliance_rolling_3weeks",
            "compliance_rolling_4weeks",
            "compliance_std_4weeks",
        ):
            assert body["compliance"][k] is None
        for k in (
            "previous_quarter_bmi",
            "previous_quarter_compliance",
            "quarterly_bmi_difference",
            "quarterly_compliance_difference",
            "bmi_rolling_2quarters",
            "compliance_rolling_2quarters",
        ):
            assert body["health"][k] is None

    def test_numeric_ranges_integer_and_positive_constraints(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return httpx.Response(200, json={"status": "SUCCESS", "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        invalid_cases = [
            # NUMERIC_RANGES violations
            ("/api/ai/research/predict/food", {**_sample_food_features(), "recorded_condition_count": 12}),
            ("/api/ai/research/predict/food", {**_sample_food_features(), "hour_sin": 1.2}),
            ("/api/ai/research/predict/food", {**_sample_food_features(), "hour_cos": -1.1}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "health_compliance_rate": 1.05}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "weekly_compliance_change": -1.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "month": 13}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "week_of_year": 0}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "compliance_rate": -0.01}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "quarter": 5}),
            # INTEGER_FEATURES violations
            ("/api/ai/research/predict/food", {**_sample_food_features(), "recorded_condition_count": 1.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "month": 6.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "week_of_year": 10.2}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "quarter": 2.5}),
            # POSITIVE_FEATURES violations
            ("/api/ai/research/predict/health", {**_sample_health_features(), "previous_quarter_bmi": 0}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "bmi_rolling_2quarters": -19.5}),
            # has_* binary indicator violation
            ("/api/ai/research/predict/food", {**_sample_food_features(), "has_hypertension": 2}),
        ]

        for endpoint, bad_features in invalid_cases:
            res = client.post(
                endpoint,
                json={"override_features": bad_features},
                headers=auth_headers,
            )
            assert res.status_code == 422, f"Expected 422 for {endpoint}"

        assert db_session.query(AiPrediction).count() == 0

    def test_food_prediction_parsed_ordering_labels_mocked(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        mock_preds = iter([1, 0])

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            pred = next(mock_preds)
            prob_1 = 0.82 if pred == 1 else 0.14
            return httpx.Response(
                200,
                json={
                    "status": "SUCCESS",
                    "model": "food_recommendation",
                    "prediction": pred,
                    "input_feature_count": 28,
                    "mode": "RESEARCH_ONLY",
                    "clinical_use_allowed": False,
                    "patient_consumption_allowed": False,
                    "class_probabilities": {"0": round(1.0 - prob_1, 4), "1": prob_1},
                    "interpretation": "Synthetic food ordering prediction. Not nutritional suitability.",
                },
            )

        _patch_ml_transport(monkeypatch, handler)

        res1 = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res1.status_code == 200
        body1 = res1.json()
        assert body1["parsed_food_result"]["prediction"] == 1
        assert body1["parsed_food_result"]["predicted_label"] == "ordered"
        assert body1["parsed_food_result"]["order_probability"] == pytest.approx(0.82)
        assert body1["parsed_food_result"]["clinical_use_allowed"] is False
        assert "not nutritional suitability" in body1["parsed_food_result"]["interpretation"].lower()

        res0 = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res0.status_code == 200
        body0 = res0.json()
        assert body0["parsed_food_result"]["prediction"] == 0
        assert body0["parsed_food_result"]["predicted_label"] == "not_ordered"
        assert body0["parsed_food_result"]["order_probability"] == pytest.approx(0.14)
        assert db_session.query(AiPrediction).count() == 2

    def test_food_prediction_missing_fields_and_invalid_response_format(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        responses = iter([
            httpx.Response(200, json={"status": "SUCCESS"}),  # missing prediction field
            httpx.Response(200, json=["unexpected-list"]),    # invalid response format
        ])

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return next(responses)

        _patch_ml_transport(monkeypatch, handler)

        res_missing = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_missing.status_code == 200
        assert res_missing.json()["parsed_food_result"] is None

        res_invalid = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_invalid.status_code == 502
        assert db_session.query(AiPrediction).count() == 1

    def test_valid_feature_construction_and_invalid_feature_types(
        self, client, db_session, sample_patient, auth_headers, monkeypatch
    ):
        hs, ds = _seed_patient_surveys(db_session, sample_patient.id)
        hs.diagnosed_conditions = ["Hypertension", "Type 2 Diabetes"]
        db_session.commit()

        assert calculate_bmi(165.0, 62.0) == 22.77
        flags = extract_condition_flags(hs.diagnosed_conditions)
        assert flags["recorded_condition_count"] == 2
        assert flags["condition_status_unknown"] == 0
        assert flags["has_hypertension"] == 1
        assert flags["has_type2_diabetes"] == 1
        assert flags["has_anemia"] == 0

        food_extra = {
            "hour_sin": 0.5,
            "hour_cos": 0.866,
            "fitness_goal": "maintain",
            "cuisine_preferences": "{'bengali': 0.41, 'north_indian': 0.54, 'biryani': 0.42}",
            "dish_name": "khichdi",
            "cuisine_type": "north_indian",
            "context_time_of_day": "12",
            "context_day": "0",
            "context_season": "winter",
        }
        built_food = build_food_features(hs, ds, extra_features=food_extra)
        assert tuple(built_food.keys()) == FOOD_FEATURE_NAMES
        assert built_food["calculated_bmi"] == 22.77
        assert built_food["has_hypertension"] == 1

        comp_extra = _sample_compliance_features()
        built_comp = build_compliance_features(hs, ds, extra_features=comp_extra)
        assert tuple(built_comp.keys()) == COMPLIANCE_FEATURE_NAMES

        health_extra = {k: v for k, v in _sample_health_features().items() if k != "current_bmi"}
        built_health = build_health_features(hs, ds, extra_features=health_extra)
        assert tuple(built_health.keys()) == HEALTH_FEATURE_NAMES
        assert built_health["current_bmi"] == 22.77

        built_all = build_all_features(
            hs,
            ds,
            extra_features={"food": food_extra, "compliance": comp_extra, "health": health_extra},
        )
        assert set(built_all.keys()) == {"food", "compliance", "health"}

        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            raise AssertionError("ML predict must not be called on invalid feature types")

        _patch_ml_transport(monkeypatch, handler)

        bad_comp = _sample_compliance_features()
        bad_comp["health_compliance_rate"] = "high"
        res_comp = client.post(
            "/api/ai/research/predict/compliance",
            json={"override_features": bad_comp},
            headers=auth_headers,
        )
        assert res_comp.status_code == 422
        assert "health_compliance_rate" in res_comp.json()["detail"]

        bad_health = _sample_health_features()
        bad_health["current_bmi"] = "normal"
        res_health = client.post(
            "/api/ai/research/predict/health",
            json={"override_features": bad_health},
            headers=auth_headers,
        )
        assert res_health.status_code == 422
        assert "current_bmi" in res_health.json()["detail"]
        assert db_session.query(AiPrediction).count() == 0

    def test_nullable_numeric_features_and_missing_condition_history(
        self, client, db_session, auth_headers, monkeypatch
    ):
        # 1. Unknown diagnosed_conditions -> recorded_condition_count is None, unknown flag is 1
        unknown_flags = extract_condition_flags(None)
        assert unknown_flags["recorded_condition_count"] is None
        assert unknown_flags["condition_status_unknown"] == 1
        assert unknown_flags["has_hypertension"] == 0

        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        forwarded: list[tuple[str, dict]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            forwarded.append((request.url.path, json.loads(request.content.decode("utf-8"))))
            return httpx.Response(200, json={"status": "SUCCESS", "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        # 2. All 12 NULLABLE_NUMERIC_FEATURES accepted as None and preserved in JSON payload
        food_null = {
            **_sample_food_features(),
            "recorded_condition_count": None,
            "condition_status_unknown": 1,
        }
        comp_null = {
            **_sample_compliance_features(),
            "previous_week_compliance": None,
            "weekly_compliance_change": None,
            "compliance_rolling_3weeks": None,
            "compliance_rolling_4weeks": None,
            "compliance_std_4weeks": None,
        }
        health_null = {
            **_sample_health_features(),
            "previous_quarter_bmi": None,
            "previous_quarter_compliance": None,
            "quarterly_bmi_difference": None,
            "quarterly_compliance_difference": None,
            "bmi_rolling_2quarters": None,
            "compliance_rolling_2quarters": None,
        }

        res_all = client.post(
            "/api/ai/research/predict/all",
            json={"override_features": {"food": food_null, "compliance": comp_null, "health": health_null}},
            headers=auth_headers,
        )
        assert res_all.status_code == 200
        path, body = forwarded[-1]
        assert path == "/predict/all"
        assert body["food"]["recorded_condition_count"] is None
        for k in (
            "previous_week_compliance",
            "weekly_compliance_change",
            "compliance_rolling_3weeks",
            "compliance_rolling_4weeks",
            "compliance_std_4weeks",
        ):
            assert body["compliance"][k] is None
        for k in (
            "previous_quarter_bmi",
            "previous_quarter_compliance",
            "quarterly_bmi_difference",
            "quarterly_compliance_difference",
            "bmi_rolling_2quarters",
            "compliance_rolling_2quarters",
        ):
            assert body["health"][k] is None

    def test_numeric_ranges_integer_and_positive_constraints(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return httpx.Response(200, json={"status": "SUCCESS", "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        invalid_cases = [
            # NUMERIC_RANGES violations
            ("/api/ai/research/predict/food", {**_sample_food_features(), "recorded_condition_count": 12}),
            ("/api/ai/research/predict/food", {**_sample_food_features(), "hour_sin": 1.2}),
            ("/api/ai/research/predict/food", {**_sample_food_features(), "hour_cos": -1.1}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "health_compliance_rate": 1.05}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "weekly_compliance_change": -1.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "month": 13}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "week_of_year": 0}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "compliance_rate": -0.01}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "quarter": 5}),
            # INTEGER_FEATURES violations
            ("/api/ai/research/predict/food", {**_sample_food_features(), "recorded_condition_count": 1.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "month": 6.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "week_of_year": 10.2}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "quarter": 2.5}),
            # POSITIVE_FEATURES violations
            ("/api/ai/research/predict/health", {**_sample_health_features(), "previous_quarter_bmi": 0}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "bmi_rolling_2quarters": -19.5}),
            # has_* binary indicator violation
            ("/api/ai/research/predict/food", {**_sample_food_features(), "has_hypertension": 2}),
        ]

        for endpoint, bad_features in invalid_cases:
            res = client.post(
                endpoint,
                json={"override_features": bad_features},
                headers=auth_headers,
            )
            assert res.status_code == 422, f"Expected 422 for {endpoint}"

        assert db_session.query(AiPrediction).count() == 0

    def test_food_prediction_parsed_ordering_labels_mocked(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        mock_preds = iter([1, 0])

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            pred = next(mock_preds)
            prob_1 = 0.82 if pred == 1 else 0.14
            return httpx.Response(
                200,
                json={
                    "status": "SUCCESS",
                    "model": "food_recommendation",
                    "prediction": pred,
                    "input_feature_count": 28,
                    "mode": "RESEARCH_ONLY",
                    "clinical_use_allowed": False,
                    "patient_consumption_allowed": False,
                    "class_probabilities": {"0": round(1.0 - prob_1, 4), "1": prob_1},
                    "interpretation": "Synthetic food ordering prediction. Not nutritional suitability.",
                },
            )

        _patch_ml_transport(monkeypatch, handler)

        res1 = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res1.status_code == 200
        body1 = res1.json()
        assert body1["parsed_food_result"]["prediction"] == 1
        assert body1["parsed_food_result"]["predicted_label"] == "ordered"
        assert body1["parsed_food_result"]["order_probability"] == pytest.approx(0.82)
        assert body1["parsed_food_result"]["clinical_use_allowed"] is False
        assert "not nutritional suitability" in body1["parsed_food_result"]["interpretation"].lower()

        res0 = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res0.status_code == 200
        body0 = res0.json()
        assert body0["parsed_food_result"]["prediction"] == 0
        assert body0["parsed_food_result"]["predicted_label"] == "not_ordered"
        assert body0["parsed_food_result"]["order_probability"] == pytest.approx(0.14)
        assert db_session.query(AiPrediction).count() == 2

    def test_food_prediction_missing_fields_and_invalid_response_format(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        responses = iter([
            httpx.Response(200, json={"status": "SUCCESS"}),  # missing prediction field
            httpx.Response(200, json=["unexpected-list"]),    # invalid response format
        ])

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return next(responses)

        _patch_ml_transport(monkeypatch, handler)

        res_missing = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_missing.status_code == 200
        assert res_missing.json()["parsed_food_result"] is None

        res_invalid = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_invalid.status_code == 502
        assert db_session.query(AiPrediction).count() == 1

    def test_categorical_metadata_validation_casing_unknowns_and_types(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        forwarded_payloads: list[dict] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            forwarded_payloads.append(json.loads(request.content.decode("utf-8")))
            return httpx.Response(200, json={"label": 1, "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        # 1. Invalid input type for categorical feature (int / list instead of str) -> 422
        bad_type = _sample_food_features()
        bad_type["allergies"] = ["eggs"]
        res_type = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": bad_type},
            headers=auth_headers,
        )
        assert res_type.status_code == 422
        assert "allergies" in res_type.json()["detail"]

        # 2. Missing required category -> 422
        missing_cat = _sample_food_features()
        del missing_cat["context_season"]
        res_missing = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": missing_cat},
            headers=auth_headers,
        )
        assert res_missing.status_code == 422
        assert "context_season" in res_missing.json()["detail"]

        # 3. Case-sensitive mismatch -> 422 (never silently lowercased)
        case_food = _sample_food_features()
        case_food["gender"] = "Female"
        res_case_food = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": case_food},
            headers=auth_headers,
        )
        assert res_case_food.status_code == 422
        assert "case-sensitive mismatch" in res_case_food.json()["detail"].lower()

        case_health = _sample_health_features()
        case_health["health_trend"] = "Improving"
        res_case_health = client.post(
            "/api/ai/research/predict/health",
            json={"override_features": case_health},
            headers=auth_headers,
        )
        assert res_case_health.status_code == 422
        assert "case-sensitive mismatch" in res_case_health.json()["detail"].lower()

        # 4. Unknown category strictly rejected with 422 (aligned with prediction.py)
        unknown_food = _sample_food_features()
        unknown_food["cuisine_type"] = "mediterranean"
        res_unknown = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": unknown_food},
            headers=auth_headers,
        )
        assert res_unknown.status_code == 422
        assert "unknown category" in res_unknown.json()["detail"].lower()

        unknown_health = _sample_health_features()
        unknown_health["health_trend"] = "rapidly_improving"
        res_unknown_health = client.post(
            "/api/ai/research/predict/health",
            json={"override_features": unknown_health},
            headers=auth_headers,
        )
        assert res_unknown_health.status_code == 422
        assert "unknown category" in res_unknown_health.json()["detail"].lower()
        assert len(forwarded_payloads) == 0

    def test_numeric_validation_nulls_types_and_documented_boundaries(
        self, client, db_session, sample_patient, auth_headers, monkeypatch
    ):
        # 1. Documented positive boundary on calculate_bmi()
        with pytest.raises(FeatureValidationError):
            calculate_bmi(0, 62.0)
        with pytest.raises(FeatureValidationError):
            calculate_bmi(165.0, -5.0)

        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return httpx.Response(200, json={"ok": True, "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        # 2. Invalid numeric types (bool / str) -> 422
        bool_age = _sample_food_features()
        bool_age["age"] = True
        assert (
            client.post(
                "/api/ai/research/predict/food",
                json={"override_features": bool_age},
                headers=auth_headers,
            ).status_code
            == 422
        )

        str_bmi = _sample_food_features()
        str_bmi["calculated_bmi"] = "22.77"
        assert (
            client.post(
                "/api/ai/research/predict/food",
                json={"override_features": str_bmi},
                headers=auth_headers,
            ).status_code
            == 422
        )

        bool_comp = _sample_compliance_features()
        bool_comp["health_compliance_rate"] = False
        assert (
            client.post(
                "/api/ai/research/predict/compliance",
                json={"override_features": bool_comp},
                headers=auth_headers,
            ).status_code
            == 422
        )

        # 3. Null numeric values -> 422
        for ep, payload in [
            ("/api/ai/research/predict/food", {**_sample_food_features(), "age": None}),
            (
                "/api/ai/research/predict/compliance",
                {**_sample_compliance_features(), "health_compliance_rate": None},
            ),
            (
                "/api/ai/research/predict/health",
                {**_sample_health_features(), "current_bmi": None},
            ),
        ]:
            assert (
                client.post(
                    ep,
                    json={"override_features": payload},
                    headers=auth_headers,
                ).status_code
                == 422
            )

        # 4. Documented boundary <= 0 for age and calculated_bmi -> 422
        zero_age = _sample_food_features()
        zero_age["age"] = 0
        assert (
            client.post(
                "/api/ai/research/predict/food",
                json={"override_features": zero_age},
                headers=auth_headers,
            ).status_code
            == 422
        )

        zero_bmi = _sample_food_features()
        zero_bmi["calculated_bmi"] = 0
        assert (
            client.post(
                "/api/ai/research/predict/food",
                json={"override_features": zero_bmi},
                headers=auth_headers,
            ).status_code
            == 422
        )

        assert db_session.query(AiPrediction).count() == 0

    def test_nullable_numeric_features_and_missing_condition_history(
        self, client, db_session, auth_headers, monkeypatch
    ):
        # 1. Unknown diagnosed_conditions -> recorded_condition_count is None, unknown flag is 1
        unknown_flags = extract_condition_flags(None)
        assert unknown_flags["recorded_condition_count"] is None
        assert unknown_flags["condition_status_unknown"] == 1
        assert unknown_flags["has_hypertension"] == 0

        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        forwarded: list[tuple[str, dict]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            forwarded.append((request.url.path, json.loads(request.content.decode("utf-8"))))
            return httpx.Response(200, json={"status": "SUCCESS", "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        # 2. All 12 NULLABLE_NUMERIC_FEATURES accepted as None and preserved in JSON payload
        food_null = {
            **_sample_food_features(),
            "recorded_condition_count": None,
            "condition_status_unknown": 1,
        }
        comp_null = {
            **_sample_compliance_features(),
            "previous_week_compliance": None,
            "weekly_compliance_change": None,
            "compliance_rolling_3weeks": None,
            "compliance_rolling_4weeks": None,
            "compliance_std_4weeks": None,
        }
        health_null = {
            **_sample_health_features(),
            "previous_quarter_bmi": None,
            "previous_quarter_compliance": None,
            "quarterly_bmi_difference": None,
            "quarterly_compliance_difference": None,
            "bmi_rolling_2quarters": None,
            "compliance_rolling_2quarters": None,
        }

        res_all = client.post(
            "/api/ai/research/predict/all",
            json={"override_features": {"food": food_null, "compliance": comp_null, "health": health_null}},
            headers=auth_headers,
        )
        assert res_all.status_code == 200
        path, body = forwarded[-1]
        assert path == "/predict/all"
        assert body["food"]["recorded_condition_count"] is None
        for k in (
            "previous_week_compliance",
            "weekly_compliance_change",
            "compliance_rolling_3weeks",
            "compliance_rolling_4weeks",
            "compliance_std_4weeks",
        ):
            assert body["compliance"][k] is None
        for k in (
            "previous_quarter_bmi",
            "previous_quarter_compliance",
            "quarterly_bmi_difference",
            "quarterly_compliance_difference",
            "bmi_rolling_2quarters",
            "compliance_rolling_2quarters",
        ):
            assert body["health"][k] is None

    def test_numeric_ranges_integer_and_positive_constraints(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return httpx.Response(200, json={"status": "SUCCESS", "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        invalid_cases = [
            # NUMERIC_RANGES violations
            ("/api/ai/research/predict/food", {**_sample_food_features(), "recorded_condition_count": 12}),
            ("/api/ai/research/predict/food", {**_sample_food_features(), "hour_sin": 1.2}),
            ("/api/ai/research/predict/food", {**_sample_food_features(), "hour_cos": -1.1}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "health_compliance_rate": 1.05}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "weekly_compliance_change": -1.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "month": 13}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "week_of_year": 0}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "compliance_rate": -0.01}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "quarter": 5}),
            # INTEGER_FEATURES violations
            ("/api/ai/research/predict/food", {**_sample_food_features(), "recorded_condition_count": 1.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "month": 6.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "week_of_year": 10.2}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "quarter": 2.5}),
            # POSITIVE_FEATURES violations
            ("/api/ai/research/predict/health", {**_sample_health_features(), "previous_quarter_bmi": 0}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "bmi_rolling_2quarters": -19.5}),
            # has_* binary indicator violation
            ("/api/ai/research/predict/food", {**_sample_food_features(), "has_hypertension": 2}),
        ]

        for endpoint, bad_features in invalid_cases:
            res = client.post(
                endpoint,
                json={"override_features": bad_features},
                headers=auth_headers,
            )
            assert res.status_code == 422, f"Expected 422 for {endpoint}"

        assert db_session.query(AiPrediction).count() == 0

    def test_food_prediction_parsed_ordering_labels_mocked(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        mock_preds = iter([1, 0])

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            pred = next(mock_preds)
            prob_1 = 0.82 if pred == 1 else 0.14
            return httpx.Response(
                200,
                json={
                    "status": "SUCCESS",
                    "model": "food_recommendation",
                    "prediction": pred,
                    "input_feature_count": 28,
                    "mode": "RESEARCH_ONLY",
                    "clinical_use_allowed": False,
                    "patient_consumption_allowed": False,
                    "class_probabilities": {"0": round(1.0 - prob_1, 4), "1": prob_1},
                    "interpretation": "Synthetic food ordering prediction. Not nutritional suitability.",
                },
            )

        _patch_ml_transport(monkeypatch, handler)

        res1 = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res1.status_code == 200
        body1 = res1.json()
        assert body1["parsed_food_result"]["prediction"] == 1
        assert body1["parsed_food_result"]["predicted_label"] == "ordered"
        assert body1["parsed_food_result"]["order_probability"] == pytest.approx(0.82)
        assert body1["parsed_food_result"]["clinical_use_allowed"] is False
        assert "not nutritional suitability" in body1["parsed_food_result"]["interpretation"].lower()

        res0 = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res0.status_code == 200
        body0 = res0.json()
        assert body0["parsed_food_result"]["prediction"] == 0
        assert body0["parsed_food_result"]["predicted_label"] == "not_ordered"
        assert body0["parsed_food_result"]["order_probability"] == pytest.approx(0.14)
        assert db_session.query(AiPrediction).count() == 2

    def test_food_prediction_missing_fields_and_invalid_response_format(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        responses = iter([
            httpx.Response(200, json={"status": "SUCCESS"}),  # missing prediction field
            httpx.Response(200, json=["unexpected-list"]),    # invalid response format
        ])

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return next(responses)

        _patch_ml_transport(monkeypatch, handler)

        res_missing = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_missing.status_code == 200
        assert res_missing.json()["parsed_food_result"] is None

        res_invalid = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_invalid.status_code == 502
        assert db_session.query(AiPrediction).count() == 1

    def test_patient_ownership_and_unauthenticated_401(
        self, client, auth_headers
    ):
        assert client.post("/api/ai/research/predict/food", json={}).status_code == 401

        other_patient = str(uuid.uuid4())
        res = client.post(
            "/api/ai/research/predict/food",
            json={"patient_id": other_patient, "override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res.status_code == 403

    def test_ml_client_failures_return_proper_codes_and_save_nothing(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        payload = {"override_features": _sample_food_features()}

        # 1. Unavailable
        def conn_err(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            raise httpx.ConnectError("Connection refused", request=request)

        _patch_ml_transport(monkeypatch, conn_err)
        assert client.post("/api/ai/research/predict/food", json=payload, headers=auth_headers).status_code == 503

        # 2. Timeout
        def timeout_err(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            raise httpx.ReadTimeout("Timed out", request=request)

        _patch_ml_transport(monkeypatch, timeout_err)
        assert client.post("/api/ai/research/predict/food", json=payload, headers=auth_headers).status_code == 504

        # 3. ML auth failure (401 -> 502)
        def auth_err(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return httpx.Response(401, json={"detail": "Unauthorized"})

        _patch_ml_transport(monkeypatch, auth_err)
        assert client.post("/api/ai/research/predict/food", json=payload, headers=auth_headers).status_code == 502

        # 4. Invalid JSON (502)
        def bad_json(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return httpx.Response(200, content=b"not-json{{{")

        _patch_ml_transport(monkeypatch, bad_json)
        assert client.post("/api/ai/research/predict/food", json=payload, headers=auth_headers).status_code == 502

        # 5. Invalid input features (422)
        def invalid_features(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return httpx.Response(422, json={"detail": "Feature mismatch"})

        _patch_ml_transport(monkeypatch, invalid_features)
        assert client.post("/api/ai/research/predict/food", json=payload, headers=auth_headers).status_code == 422

        assert db_session.query(AiPrediction).count() == 0

    def test_nullable_numeric_features_and_missing_condition_history(
        self, client, db_session, auth_headers, monkeypatch
    ):
        # 1. Unknown diagnosed_conditions -> recorded_condition_count is None, unknown flag is 1
        unknown_flags = extract_condition_flags(None)
        assert unknown_flags["recorded_condition_count"] is None
        assert unknown_flags["condition_status_unknown"] == 1
        assert unknown_flags["has_hypertension"] == 0

        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        forwarded: list[tuple[str, dict]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            forwarded.append((request.url.path, json.loads(request.content.decode("utf-8"))))
            return httpx.Response(200, json={"status": "SUCCESS", "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        # 2. All 12 NULLABLE_NUMERIC_FEATURES accepted as None and preserved in JSON payload
        food_null = {
            **_sample_food_features(),
            "recorded_condition_count": None,
            "condition_status_unknown": 1,
        }
        comp_null = {
            **_sample_compliance_features(),
            "previous_week_compliance": None,
            "weekly_compliance_change": None,
            "compliance_rolling_3weeks": None,
            "compliance_rolling_4weeks": None,
            "compliance_std_4weeks": None,
        }
        health_null = {
            **_sample_health_features(),
            "previous_quarter_bmi": None,
            "previous_quarter_compliance": None,
            "quarterly_bmi_difference": None,
            "quarterly_compliance_difference": None,
            "bmi_rolling_2quarters": None,
            "compliance_rolling_2quarters": None,
        }

        res_all = client.post(
            "/api/ai/research/predict/all",
            json={"override_features": {"food": food_null, "compliance": comp_null, "health": health_null}},
            headers=auth_headers,
        )
        assert res_all.status_code == 200
        path, body = forwarded[-1]
        assert path == "/predict/all"
        assert body["food"]["recorded_condition_count"] is None
        for k in (
            "previous_week_compliance",
            "weekly_compliance_change",
            "compliance_rolling_3weeks",
            "compliance_rolling_4weeks",
            "compliance_std_4weeks",
        ):
            assert body["compliance"][k] is None
        for k in (
            "previous_quarter_bmi",
            "previous_quarter_compliance",
            "quarterly_bmi_difference",
            "quarterly_compliance_difference",
            "bmi_rolling_2quarters",
            "compliance_rolling_2quarters",
        ):
            assert body["health"][k] is None

    def test_numeric_ranges_integer_and_positive_constraints(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return httpx.Response(200, json={"status": "SUCCESS", "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        invalid_cases = [
            # NUMERIC_RANGES violations
            ("/api/ai/research/predict/food", {**_sample_food_features(), "recorded_condition_count": 12}),
            ("/api/ai/research/predict/food", {**_sample_food_features(), "hour_sin": 1.2}),
            ("/api/ai/research/predict/food", {**_sample_food_features(), "hour_cos": -1.1}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "health_compliance_rate": 1.05}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "weekly_compliance_change": -1.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "month": 13}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "week_of_year": 0}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "compliance_rate": -0.01}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "quarter": 5}),
            # INTEGER_FEATURES violations
            ("/api/ai/research/predict/food", {**_sample_food_features(), "recorded_condition_count": 1.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "month": 6.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "week_of_year": 10.2}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "quarter": 2.5}),
            # POSITIVE_FEATURES violations
            ("/api/ai/research/predict/health", {**_sample_health_features(), "previous_quarter_bmi": 0}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "bmi_rolling_2quarters": -19.5}),
            # has_* binary indicator violation
            ("/api/ai/research/predict/food", {**_sample_food_features(), "has_hypertension": 2}),
        ]

        for endpoint, bad_features in invalid_cases:
            res = client.post(
                endpoint,
                json={"override_features": bad_features},
                headers=auth_headers,
            )
            assert res.status_code == 422, f"Expected 422 for {endpoint}"

        assert db_session.query(AiPrediction).count() == 0

    def test_food_prediction_parsed_ordering_labels_mocked(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        mock_preds = iter([1, 0])

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            pred = next(mock_preds)
            prob_1 = 0.82 if pred == 1 else 0.14
            return httpx.Response(
                200,
                json={
                    "status": "SUCCESS",
                    "model": "food_recommendation",
                    "prediction": pred,
                    "input_feature_count": 28,
                    "mode": "RESEARCH_ONLY",
                    "clinical_use_allowed": False,
                    "patient_consumption_allowed": False,
                    "class_probabilities": {"0": round(1.0 - prob_1, 4), "1": prob_1},
                    "interpretation": "Synthetic food ordering prediction. Not nutritional suitability.",
                },
            )

        _patch_ml_transport(monkeypatch, handler)

        res1 = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res1.status_code == 200
        body1 = res1.json()
        assert body1["parsed_food_result"]["prediction"] == 1
        assert body1["parsed_food_result"]["predicted_label"] == "ordered"
        assert body1["parsed_food_result"]["order_probability"] == pytest.approx(0.82)
        assert body1["parsed_food_result"]["clinical_use_allowed"] is False
        assert "not nutritional suitability" in body1["parsed_food_result"]["interpretation"].lower()

        res0 = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res0.status_code == 200
        body0 = res0.json()
        assert body0["parsed_food_result"]["prediction"] == 0
        assert body0["parsed_food_result"]["predicted_label"] == "not_ordered"
        assert body0["parsed_food_result"]["order_probability"] == pytest.approx(0.14)
        assert db_session.query(AiPrediction).count() == 2

    def test_food_prediction_missing_fields_and_invalid_response_format(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        responses = iter([
            httpx.Response(200, json={"status": "SUCCESS"}),  # missing prediction field
            httpx.Response(200, json=["unexpected-list"]),    # invalid response format
        ])

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return next(responses)

        _patch_ml_transport(monkeypatch, handler)

        res_missing = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_missing.status_code == 200
        assert res_missing.json()["parsed_food_result"] is None

        res_invalid = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_invalid.status_code == 502
        assert db_session.query(AiPrediction).count() == 1

    def test_valid_feature_construction_and_invalid_feature_types(
        self, client, db_session, sample_patient, auth_headers, monkeypatch
    ):
        hs, ds = _seed_patient_surveys(db_session, sample_patient.id)
        hs.diagnosed_conditions = ["Hypertension", "Type 2 Diabetes"]
        db_session.commit()

        assert calculate_bmi(165.0, 62.0) == 22.77
        flags = extract_condition_flags(hs.diagnosed_conditions)
        assert flags["recorded_condition_count"] == 2
        assert flags["condition_status_unknown"] == 0
        assert flags["has_hypertension"] == 1
        assert flags["has_type2_diabetes"] == 1
        assert flags["has_anemia"] == 0

        food_extra = {
            "hour_sin": 0.5,
            "hour_cos": 0.866,
            "fitness_goal": "maintain",
            "cuisine_preferences": "{'bengali': 0.41, 'north_indian': 0.54, 'biryani': 0.42}",
            "dish_name": "khichdi",
            "cuisine_type": "north_indian",
            "context_time_of_day": "12",
            "context_day": "0",
            "context_season": "winter",
        }
        built_food = build_food_features(hs, ds, extra_features=food_extra)
        assert tuple(built_food.keys()) == FOOD_FEATURE_NAMES
        assert built_food["calculated_bmi"] == 22.77
        assert built_food["has_hypertension"] == 1

        comp_extra = _sample_compliance_features()
        built_comp = build_compliance_features(hs, ds, extra_features=comp_extra)
        assert tuple(built_comp.keys()) == COMPLIANCE_FEATURE_NAMES

        health_extra = {k: v for k, v in _sample_health_features().items() if k != "current_bmi"}
        built_health = build_health_features(hs, ds, extra_features=health_extra)
        assert tuple(built_health.keys()) == HEALTH_FEATURE_NAMES
        assert built_health["current_bmi"] == 22.77

        built_all = build_all_features(
            hs,
            ds,
            extra_features={"food": food_extra, "compliance": comp_extra, "health": health_extra},
        )
        assert set(built_all.keys()) == {"food", "compliance", "health"}

        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            raise AssertionError("ML predict must not be called on invalid feature types")

        _patch_ml_transport(monkeypatch, handler)

        bad_comp = _sample_compliance_features()
        bad_comp["health_compliance_rate"] = "high"
        res_comp = client.post(
            "/api/ai/research/predict/compliance",
            json={"override_features": bad_comp},
            headers=auth_headers,
        )
        assert res_comp.status_code == 422
        assert "health_compliance_rate" in res_comp.json()["detail"]

        bad_health = _sample_health_features()
        bad_health["current_bmi"] = "normal"
        res_health = client.post(
            "/api/ai/research/predict/health",
            json={"override_features": bad_health},
            headers=auth_headers,
        )
        assert res_health.status_code == 422
        assert "current_bmi" in res_health.json()["detail"]
        assert db_session.query(AiPrediction).count() == 0

    def test_nullable_numeric_features_and_missing_condition_history(
        self, client, db_session, auth_headers, monkeypatch
    ):
        # 1. Unknown diagnosed_conditions -> recorded_condition_count is None, unknown flag is 1
        unknown_flags = extract_condition_flags(None)
        assert unknown_flags["recorded_condition_count"] is None
        assert unknown_flags["condition_status_unknown"] == 1
        assert unknown_flags["has_hypertension"] == 0

        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        forwarded: list[tuple[str, dict]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            forwarded.append((request.url.path, json.loads(request.content.decode("utf-8"))))
            return httpx.Response(200, json={"status": "SUCCESS", "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        # 2. All 12 NULLABLE_NUMERIC_FEATURES accepted as None and preserved in JSON payload
        food_null = {
            **_sample_food_features(),
            "recorded_condition_count": None,
            "condition_status_unknown": 1,
        }
        comp_null = {
            **_sample_compliance_features(),
            "previous_week_compliance": None,
            "weekly_compliance_change": None,
            "compliance_rolling_3weeks": None,
            "compliance_rolling_4weeks": None,
            "compliance_std_4weeks": None,
        }
        health_null = {
            **_sample_health_features(),
            "previous_quarter_bmi": None,
            "previous_quarter_compliance": None,
            "quarterly_bmi_difference": None,
            "quarterly_compliance_difference": None,
            "bmi_rolling_2quarters": None,
            "compliance_rolling_2quarters": None,
        }

        res_all = client.post(
            "/api/ai/research/predict/all",
            json={"override_features": {"food": food_null, "compliance": comp_null, "health": health_null}},
            headers=auth_headers,
        )
        assert res_all.status_code == 200
        path, body = forwarded[-1]
        assert path == "/predict/all"
        assert body["food"]["recorded_condition_count"] is None
        for k in (
            "previous_week_compliance",
            "weekly_compliance_change",
            "compliance_rolling_3weeks",
            "compliance_rolling_4weeks",
            "compliance_std_4weeks",
        ):
            assert body["compliance"][k] is None
        for k in (
            "previous_quarter_bmi",
            "previous_quarter_compliance",
            "quarterly_bmi_difference",
            "quarterly_compliance_difference",
            "bmi_rolling_2quarters",
            "compliance_rolling_2quarters",
        ):
            assert body["health"][k] is None

    def test_numeric_ranges_integer_and_positive_constraints(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return httpx.Response(200, json={"status": "SUCCESS", "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        invalid_cases = [
            # NUMERIC_RANGES violations
            ("/api/ai/research/predict/food", {**_sample_food_features(), "recorded_condition_count": 12}),
            ("/api/ai/research/predict/food", {**_sample_food_features(), "hour_sin": 1.2}),
            ("/api/ai/research/predict/food", {**_sample_food_features(), "hour_cos": -1.1}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "health_compliance_rate": 1.05}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "weekly_compliance_change": -1.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "month": 13}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "week_of_year": 0}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "compliance_rate": -0.01}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "quarter": 5}),
            # INTEGER_FEATURES violations
            ("/api/ai/research/predict/food", {**_sample_food_features(), "recorded_condition_count": 1.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "month": 6.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "week_of_year": 10.2}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "quarter": 2.5}),
            # POSITIVE_FEATURES violations
            ("/api/ai/research/predict/health", {**_sample_health_features(), "previous_quarter_bmi": 0}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "bmi_rolling_2quarters": -19.5}),
            # has_* binary indicator violation
            ("/api/ai/research/predict/food", {**_sample_food_features(), "has_hypertension": 2}),
        ]

        for endpoint, bad_features in invalid_cases:
            res = client.post(
                endpoint,
                json={"override_features": bad_features},
                headers=auth_headers,
            )
            assert res.status_code == 422, f"Expected 422 for {endpoint}"

        assert db_session.query(AiPrediction).count() == 0

    def test_food_prediction_parsed_ordering_labels_mocked(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        mock_preds = iter([1, 0])

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            pred = next(mock_preds)
            prob_1 = 0.82 if pred == 1 else 0.14
            return httpx.Response(
                200,
                json={
                    "status": "SUCCESS",
                    "model": "food_recommendation",
                    "prediction": pred,
                    "input_feature_count": 28,
                    "mode": "RESEARCH_ONLY",
                    "clinical_use_allowed": False,
                    "patient_consumption_allowed": False,
                    "class_probabilities": {"0": round(1.0 - prob_1, 4), "1": prob_1},
                    "interpretation": "Synthetic food ordering prediction. Not nutritional suitability.",
                },
            )

        _patch_ml_transport(monkeypatch, handler)

        res1 = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res1.status_code == 200
        body1 = res1.json()
        assert body1["parsed_food_result"]["prediction"] == 1
        assert body1["parsed_food_result"]["predicted_label"] == "ordered"
        assert body1["parsed_food_result"]["order_probability"] == pytest.approx(0.82)
        assert body1["parsed_food_result"]["clinical_use_allowed"] is False
        assert "not nutritional suitability" in body1["parsed_food_result"]["interpretation"].lower()

        res0 = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res0.status_code == 200
        body0 = res0.json()
        assert body0["parsed_food_result"]["prediction"] == 0
        assert body0["parsed_food_result"]["predicted_label"] == "not_ordered"
        assert body0["parsed_food_result"]["order_probability"] == pytest.approx(0.14)
        assert db_session.query(AiPrediction).count() == 2

    def test_food_prediction_missing_fields_and_invalid_response_format(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        responses = iter([
            httpx.Response(200, json={"status": "SUCCESS"}),  # missing prediction field
            httpx.Response(200, json=["unexpected-list"]),    # invalid response format
        ])

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return next(responses)

        _patch_ml_transport(monkeypatch, handler)

        res_missing = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_missing.status_code == 200
        assert res_missing.json()["parsed_food_result"] is None

        res_invalid = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_invalid.status_code == 502
        assert db_session.query(AiPrediction).count() == 1

    def test_categorical_metadata_validation_casing_unknowns_and_types(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        forwarded_payloads: list[dict] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            forwarded_payloads.append(json.loads(request.content.decode("utf-8")))
            return httpx.Response(200, json={"label": 1, "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        # 1. Invalid input type for categorical feature (int / list instead of str) -> 422
        bad_type = _sample_food_features()
        bad_type["allergies"] = ["eggs"]
        res_type = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": bad_type},
            headers=auth_headers,
        )
        assert res_type.status_code == 422
        assert "allergies" in res_type.json()["detail"]

        # 2. Missing required category -> 422
        missing_cat = _sample_food_features()
        del missing_cat["context_season"]
        res_missing = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": missing_cat},
            headers=auth_headers,
        )
        assert res_missing.status_code == 422
        assert "context_season" in res_missing.json()["detail"]

        # 3. Case-sensitive mismatch -> 422 (never silently lowercased)
        case_food = _sample_food_features()
        case_food["gender"] = "Female"
        res_case_food = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": case_food},
            headers=auth_headers,
        )
        assert res_case_food.status_code == 422
        assert "case-sensitive mismatch" in res_case_food.json()["detail"].lower()

        case_health = _sample_health_features()
        case_health["health_trend"] = "Improving"
        res_case_health = client.post(
            "/api/ai/research/predict/health",
            json={"override_features": case_health},
            headers=auth_headers,
        )
        assert res_case_health.status_code == 422
        assert "case-sensitive mismatch" in res_case_health.json()["detail"].lower()

        # 4. Unknown category strictly rejected with 422 (aligned with prediction.py)
        unknown_food = _sample_food_features()
        unknown_food["cuisine_type"] = "mediterranean"
        res_unknown = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": unknown_food},
            headers=auth_headers,
        )
        assert res_unknown.status_code == 422
        assert "unknown category" in res_unknown.json()["detail"].lower()

        unknown_health = _sample_health_features()
        unknown_health["health_trend"] = "rapidly_improving"
        res_unknown_health = client.post(
            "/api/ai/research/predict/health",
            json={"override_features": unknown_health},
            headers=auth_headers,
        )
        assert res_unknown_health.status_code == 422
        assert "unknown category" in res_unknown_health.json()["detail"].lower()
        assert len(forwarded_payloads) == 0

    def test_numeric_validation_nulls_types_and_documented_boundaries(
        self, client, db_session, sample_patient, auth_headers, monkeypatch
    ):
        # 1. Documented positive boundary on calculate_bmi()
        with pytest.raises(FeatureValidationError):
            calculate_bmi(0, 62.0)
        with pytest.raises(FeatureValidationError):
            calculate_bmi(165.0, -5.0)

        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return httpx.Response(200, json={"ok": True, "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        # 2. Invalid numeric types (bool / str) -> 422
        bool_age = _sample_food_features()
        bool_age["age"] = True
        assert (
            client.post(
                "/api/ai/research/predict/food",
                json={"override_features": bool_age},
                headers=auth_headers,
            ).status_code
            == 422
        )

        str_bmi = _sample_food_features()
        str_bmi["calculated_bmi"] = "22.77"
        assert (
            client.post(
                "/api/ai/research/predict/food",
                json={"override_features": str_bmi},
                headers=auth_headers,
            ).status_code
            == 422
        )

        bool_comp = _sample_compliance_features()
        bool_comp["health_compliance_rate"] = False
        assert (
            client.post(
                "/api/ai/research/predict/compliance",
                json={"override_features": bool_comp},
                headers=auth_headers,
            ).status_code
            == 422
        )

        # 3. Null numeric values -> 422
        for ep, payload in [
            ("/api/ai/research/predict/food", {**_sample_food_features(), "age": None}),
            (
                "/api/ai/research/predict/compliance",
                {**_sample_compliance_features(), "health_compliance_rate": None},
            ),
            (
                "/api/ai/research/predict/health",
                {**_sample_health_features(), "current_bmi": None},
            ),
        ]:
            assert (
                client.post(
                    ep,
                    json={"override_features": payload},
                    headers=auth_headers,
                ).status_code
                == 422
            )

        # 4. Documented boundary <= 0 for age and calculated_bmi -> 422
        zero_age = _sample_food_features()
        zero_age["age"] = 0
        assert (
            client.post(
                "/api/ai/research/predict/food",
                json={"override_features": zero_age},
                headers=auth_headers,
            ).status_code
            == 422
        )

        zero_bmi = _sample_food_features()
        zero_bmi["calculated_bmi"] = 0
        assert (
            client.post(
                "/api/ai/research/predict/food",
                json={"override_features": zero_bmi},
                headers=auth_headers,
            ).status_code
            == 422
        )

        assert db_session.query(AiPrediction).count() == 0

    def test_nullable_numeric_features_and_missing_condition_history(
        self, client, db_session, auth_headers, monkeypatch
    ):
        # 1. Unknown diagnosed_conditions -> recorded_condition_count is None, unknown flag is 1
        unknown_flags = extract_condition_flags(None)
        assert unknown_flags["recorded_condition_count"] is None
        assert unknown_flags["condition_status_unknown"] == 1
        assert unknown_flags["has_hypertension"] == 0

        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        forwarded: list[tuple[str, dict]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            forwarded.append((request.url.path, json.loads(request.content.decode("utf-8"))))
            return httpx.Response(200, json={"status": "SUCCESS", "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        # 2. All 12 NULLABLE_NUMERIC_FEATURES accepted as None and preserved in JSON payload
        food_null = {
            **_sample_food_features(),
            "recorded_condition_count": None,
            "condition_status_unknown": 1,
        }
        comp_null = {
            **_sample_compliance_features(),
            "previous_week_compliance": None,
            "weekly_compliance_change": None,
            "compliance_rolling_3weeks": None,
            "compliance_rolling_4weeks": None,
            "compliance_std_4weeks": None,
        }
        health_null = {
            **_sample_health_features(),
            "previous_quarter_bmi": None,
            "previous_quarter_compliance": None,
            "quarterly_bmi_difference": None,
            "quarterly_compliance_difference": None,
            "bmi_rolling_2quarters": None,
            "compliance_rolling_2quarters": None,
        }

        res_all = client.post(
            "/api/ai/research/predict/all",
            json={"override_features": {"food": food_null, "compliance": comp_null, "health": health_null}},
            headers=auth_headers,
        )
        assert res_all.status_code == 200
        path, body = forwarded[-1]
        assert path == "/predict/all"
        assert body["food"]["recorded_condition_count"] is None
        for k in (
            "previous_week_compliance",
            "weekly_compliance_change",
            "compliance_rolling_3weeks",
            "compliance_rolling_4weeks",
            "compliance_std_4weeks",
        ):
            assert body["compliance"][k] is None
        for k in (
            "previous_quarter_bmi",
            "previous_quarter_compliance",
            "quarterly_bmi_difference",
            "quarterly_compliance_difference",
            "bmi_rolling_2quarters",
            "compliance_rolling_2quarters",
        ):
            assert body["health"][k] is None

    def test_numeric_ranges_integer_and_positive_constraints(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return httpx.Response(200, json={"status": "SUCCESS", "model_version": "1.0"})

        _patch_ml_transport(monkeypatch, handler)

        invalid_cases = [
            # NUMERIC_RANGES violations
            ("/api/ai/research/predict/food", {**_sample_food_features(), "recorded_condition_count": 12}),
            ("/api/ai/research/predict/food", {**_sample_food_features(), "hour_sin": 1.2}),
            ("/api/ai/research/predict/food", {**_sample_food_features(), "hour_cos": -1.1}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "health_compliance_rate": 1.05}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "weekly_compliance_change": -1.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "month": 13}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "week_of_year": 0}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "compliance_rate": -0.01}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "quarter": 5}),
            # INTEGER_FEATURES violations
            ("/api/ai/research/predict/food", {**_sample_food_features(), "recorded_condition_count": 1.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "month": 6.5}),
            ("/api/ai/research/predict/compliance", {**_sample_compliance_features(), "week_of_year": 10.2}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "quarter": 2.5}),
            # POSITIVE_FEATURES violations
            ("/api/ai/research/predict/health", {**_sample_health_features(), "previous_quarter_bmi": 0}),
            ("/api/ai/research/predict/health", {**_sample_health_features(), "bmi_rolling_2quarters": -19.5}),
            # has_* binary indicator violation
            ("/api/ai/research/predict/food", {**_sample_food_features(), "has_hypertension": 2}),
        ]

        for endpoint, bad_features in invalid_cases:
            res = client.post(
                endpoint,
                json={"override_features": bad_features},
                headers=auth_headers,
            )
            assert res.status_code == 422, f"Expected 422 for {endpoint}"

        assert db_session.query(AiPrediction).count() == 0

    def test_food_prediction_parsed_ordering_labels_mocked(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        mock_preds = iter([1, 0])

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            pred = next(mock_preds)
            prob_1 = 0.82 if pred == 1 else 0.14
            return httpx.Response(
                200,
                json={
                    "status": "SUCCESS",
                    "model": "food_recommendation",
                    "prediction": pred,
                    "input_feature_count": 28,
                    "mode": "RESEARCH_ONLY",
                    "clinical_use_allowed": False,
                    "patient_consumption_allowed": False,
                    "class_probabilities": {"0": round(1.0 - prob_1, 4), "1": prob_1},
                    "interpretation": "Synthetic food ordering prediction. Not nutritional suitability.",
                },
            )

        _patch_ml_transport(monkeypatch, handler)

        res1 = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res1.status_code == 200
        body1 = res1.json()
        assert body1["parsed_food_result"]["prediction"] == 1
        assert body1["parsed_food_result"]["predicted_label"] == "ordered"
        assert body1["parsed_food_result"]["order_probability"] == pytest.approx(0.82)
        assert body1["parsed_food_result"]["clinical_use_allowed"] is False
        assert "not nutritional suitability" in body1["parsed_food_result"]["interpretation"].lower()

        res0 = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res0.status_code == 200
        body0 = res0.json()
        assert body0["parsed_food_result"]["prediction"] == 0
        assert body0["parsed_food_result"]["predicted_label"] == "not_ordered"
        assert body0["parsed_food_result"]["order_probability"] == pytest.approx(0.14)
        assert db_session.query(AiPrediction).count() == 2

    def test_food_prediction_missing_fields_and_invalid_response_format(
        self, client, db_session, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        responses = iter([
            httpx.Response(200, json={"status": "SUCCESS"}),  # missing prediction field
            httpx.Response(200, json=["unexpected-list"]),    # invalid response format
        ])

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return next(responses)

        _patch_ml_transport(monkeypatch, handler)

        res_missing = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_missing.status_code == 200
        assert res_missing.json()["parsed_food_result"] is None

        res_invalid = client.post(
            "/api/ai/research/predict/food",
            json={"override_features": _sample_food_features()},
            headers=auth_headers,
        )
        assert res_invalid.status_code == 502
        assert db_session.query(AiPrediction).count() == 1
