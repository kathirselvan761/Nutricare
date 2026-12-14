import asyncio
import json
import uuid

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
    build_compliance_features,
    build_food_features,
    build_health_features,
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
        "gender": "Female",
        "activity_level": "Moderately Active",
        "fitness_goal": "Maintenance",
        "dietary_restrictions": "Gluten-free",
        "allergies": "Peanuts",
        "cuisine_preferences": "Indian",
        "dish_name": "Dal Khichdi",
        "cuisine_type": "Indian",
        "context_time_of_day": "Lunch",
        "context_day": "Monday",
        "context_season": "Winter",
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
        "health_trend": "Improving",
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
