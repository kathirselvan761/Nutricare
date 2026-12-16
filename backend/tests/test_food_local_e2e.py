import json
import uuid
from uuid import UUID

import httpx
import pytest

from app import config
from app.models import AiPrediction, DietSurvey, HealthSurvey
from app.services import ai_service
from app.services.feature_engineering import FOOD_FEATURE_NAMES, FeatureValidationError
from app.services.food_feature_mapper import (
    build_mapped_food_features,
    select_candidate_dish,
)

_REAL_ASYNC_CLIENT = httpx.AsyncClient


def _patch_ml_transport(monkeypatch, handler):
    transport = httpx.MockTransport(handler)

    def _mock_client(*args, **kwargs):
        kwargs["transport"] = transport
        return _REAL_ASYNC_CLIENT(*args, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", _mock_client)


@pytest.fixture(autouse=True)
def _reset_flags(monkeypatch):
    ai_service.clear_ai_status_cache()
    monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", False)
    yield
    ai_service.clear_ai_status_cache()


class TestFoodRecommendationLocalE2E:
    """Local end-to-end integration tests for Food Recommendation using mocked ML responses."""

    def test_complete_patient_workflow_and_repeated_predictions(
        self, client, db_session, monkeypatch
    ):
        # 1. Authenticate as a patient
        reg_res = client.post(
            "/api/auth/register",
            json={
                "full_name": "E2E Test Patient",
                "email": "e2e_food_patient@example.com",
                "password": "TestPassword123!",
                "phone_number": "+919876543210",
            },
        )
        assert reg_res.status_code in (200, 201)
        auth_body = reg_res.json()
        patient_id = auth_body["patient_id"]
        headers = {"Authorization": f"Bearer {auth_body['access_token']}"}

        # 2. Create & retrieve Health Survey
        hs_res = client.post(
            "/api/health-surveys/",
            json={
                "age": 32,
                "gender": "Female",
                "height_cm": 165.0,
                "weight_kg": 62.0,
                "diagnosed_conditions": ["Hypertension"],
                "medications": [],
                "activity_level": "Moderately Active",
                "smoking_status": "Non-smoker",
            },
            headers=headers,
        )
        assert hs_res.status_code in (200, 201)
        hs_get = client.get(f"/api/health-surveys/{patient_id}", headers=headers)
        assert hs_get.status_code == 200

        # 3. Create & retrieve Diet Survey
        ds_res = client.post(
            "/api/diet-surveys/",
            json={
                "food_preference": "Vegetarian",
                "allergies": ["Peanuts", "Eggs"],
                "dietary_restrictions": ["Low-GI"],
                "meals_per_day": 3,
                "water_intake_ml": 2200,
            },
            headers=headers,
        )
        assert ds_res.status_code in (200, 201)
        ds_get = client.get(f"/api/diet-surveys/{patient_id}", headers=headers)
        assert ds_get.status_code == 200

        # 4. Upsert & retrieve Patient Preferences
        pref_res = client.put(
            "/api/patients/me/preferences",
            json={
                "fitness_goal": "Maintain",
                "cuisine_preferences": ["north_indian", "bengali"],
            },
            headers=headers,
        )
        assert pref_res.status_code == 200
        pref_get = client.get("/api/patients/me/preferences", headers=headers)
        assert pref_get.status_code == 200
        pref_data = pref_get.json()

        # Verify unweighted ARRAY(Text) from PatientPreference is strictly rejected (no weight fabrication)
        hs_obj = (
            db_session.query(HealthSurvey)
            .filter(HealthSurvey.patient_id == UUID(patient_id))
            .order_by(HealthSurvey.created_at.desc())
            .first()
        )
        ds_obj = (
            db_session.query(DietSurvey)
            .filter(DietSurvey.patient_id == UUID(patient_id))
            .order_by(DietSurvey.created_at.desc())
            .first()
        )
        with pytest.raises(FeatureValidationError):
            build_mapped_food_features(
                hs_obj,
                ds_obj,
                fitness_goal=pref_data["fitness_goal"],
                cuisine_preferences=pref_data["cuisine_preferences"],
                dish_name="Khichdi",
                cuisine_type="North Indian",
                context_time_of_day=12,
                context_day="Wednesday",
                context_season="Winter",
            )

        # 5-7. Construct 28 features using food_feature_mapper.py + verified candidate dish
        candidate = select_candidate_dish("Khichdi", "North Indian")
        mapped_features = build_mapped_food_features(
            hs_obj,
            ds_obj,
            fitness_goal=pref_data["fitness_goal"],
            cuisine_preferences="{'bengali': 0.41, 'north_indian': 0.54, 'biryani': 0.42}",
            dish_name=candidate["dish_name"],
            cuisine_type=candidate["cuisine_type"],
            context_time_of_day=12,
            context_day="Wednesday",
            context_season="Winter",
        )
        assert len(mapped_features) == 28
        assert tuple(mapped_features.keys()) == FOOD_FEATURE_NAMES

        # 8-11. Execute mocked research prediction endpoint & verify persistence
        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)
        captured_ml_requests: list[dict] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            body = json.loads(request.content.decode("utf-8"))
            captured_ml_requests.append(body)
            return httpx.Response(
                200,
                json={
                    "status": "SUCCESS",
                    "model": "food_recommendation",
                    "prediction": 1,
                    "input_feature_count": 28,
                    "mode": "RESEARCH_ONLY",
                    "clinical_use_allowed": False,
                    "patient_consumption_allowed": False,
                    "class_probabilities": {"0": 0.18, "1": 0.82},
                    "interpretation": "Synthetic food ordering prediction. Not nutritional suitability.",
                },
            )

        _patch_ml_transport(monkeypatch, handler)

        pred_res_1 = client.post(
            "/api/ai/research/predict/food",
            json={"synthetic_data": True, "override_features": mapped_features},
            headers=headers,
        )
        assert pred_res_1.status_code == 200
        body_1 = pred_res_1.json()
        assert body_1["patient_id"] == patient_id
        assert body_1["model_name"] == "food_recommendation"
        assert body_1["research_only"] is True
        assert body_1["parsed_food_result"]["prediction"] == 1
        assert body_1["parsed_food_result"]["predicted_label"] == "ordered"
        assert body_1["parsed_food_result"]["order_probability"] == pytest.approx(0.82)
        assert body_1["parsed_food_result"]["clinical_use_allowed"] is False

        # Verify MLClient wrapper & exact 28-feature ordering
        assert len(captured_ml_requests) == 1
        assert set(captured_ml_requests[0].keys()) == {"synthetic_data", "features"}
        assert tuple(captured_ml_requests[0]["features"].keys()) == FOOD_FEATURE_NAMES

        # Verify repeated/duplicate prediction appends a second AiPrediction record
        pred_res_2 = client.post(
            "/api/ai/research/predict/food",
            json={"synthetic_data": True, "override_features": mapped_features},
            headers=headers,
        )
        assert pred_res_2.status_code == 200
        persisted = (
            db_session.query(AiPrediction)
            .filter(AiPrediction.patient_id == UUID(patient_id))
            .all()
        )
        assert len(persisted) == 2
        assert persisted[0].input_snapshot["dish_name"] == "khichdi"

    def test_missing_surveys_preferences_and_unsupported_inputs(
        self, client, db_session, sample_patient, auth_headers
    ):
        # Missing patient preferences -> 404
        pref_missing = client.get("/api/patients/me/preferences", headers=auth_headers)
        assert pref_missing.status_code == 404

        # Missing health survey / diet survey -> FeatureValidationError
        with pytest.raises(FeatureValidationError):
            build_mapped_food_features(
                None,
                None,
                fitness_goal="maintain",
                cuisine_preferences="{'bengali': 0.41, 'north_indian': 0.54, 'biryani': 0.42}",
                dish_name="khichdi",
                cuisine_type="north_indian",
                context_time_of_day=12,
                context_day=0,
                context_season="winter",
            )

        # Unsupported dish / cuisine
        with pytest.raises(FeatureValidationError):
            select_candidate_dish("pizza", "italian")

    def test_mocked_ml_timeout_http_errors_invalid_response_and_security(
        self, client, db_session, sample_patient, auth_headers, monkeypatch
    ):
        # Unauthorized request -> 401
        unauth = client.post("/api/ai/research/predict/food", json={"override_features": {}})
        assert unauth.status_code == 401

        # Ownership enforcement (patient A requesting another patient's UUID) -> 403
        forbidden = client.post(
            "/api/ai/research/predict/food",
            json={"patient_id": str(uuid.uuid4()), "override_features": {}},
            headers=auth_headers,
        )
        assert forbidden.status_code == 403

        monkeypatch.setattr(config, "ML_RESEARCH_INFERENCE_ENABLED", True)

        # Valid 28-feature payload from mapper
        hs = HealthSurvey(
            patient_id=sample_patient.id,
            age=30,
            gender="Male",
            height_cm=175.0,
            weight_kg=72.0,
            diagnosed_conditions=["None"],
            medications=[],
            activity_level="Sedentary",
            smoking_status="Non-smoker",
        )
        ds = DietSurvey(
            patient_id=sample_patient.id,
            food_preference="Non-Veg",
            allergies=[],
            dietary_restrictions=["Low-Sodium"],
            meals_per_day=3,
            water_intake_ml=2000,
        )
        valid_features = build_mapped_food_features(
            hs,
            ds,
            fitness_goal="general_health",
            cuisine_preferences="{'bengali': 0.41, 'north_indian': 0.54, 'biryani': 0.42}",
            dish_name="roti",
            cuisine_type="staple",
            context_time_of_day=13,
            context_day=1,
            context_season="summer",
        )

        def safety_ok_handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            raise AssertionError("ML predict must not be called for incomplete features")

        _patch_ml_transport(monkeypatch, safety_ok_handler)

        # Missing feature count -> 422
        incomplete = dict(valid_features)
        del incomplete["context_season"]
        assert (
            client.post(
                "/api/ai/research/predict/food",
                json={"override_features": incomplete},
                headers=auth_headers,
            ).status_code
            == 422
        )

        # Mocked ML timeout -> 504
        def timeout_handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            raise httpx.ReadTimeout("Simulated ML timeout")

        _patch_ml_transport(monkeypatch, timeout_handler)
        assert (
            client.post(
                "/api/ai/research/predict/food",
                json={"override_features": valid_features},
                headers=auth_headers,
            ).status_code
            == 504
        )

        # Mocked ML HTTP 500 -> 502
        def http_err_handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return httpx.Response(500, json={"detail": "Internal error"})

        _patch_ml_transport(monkeypatch, http_err_handler)
        assert (
            client.post(
                "/api/ai/research/predict/food",
                json={"override_features": valid_features},
                headers=auth_headers,
            ).status_code
            == 502
        )

        # Mocked invalid JSON response -> 502
        def bad_json_handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/safety":
                return httpx.Response(200, json={"research_predictions_enabled": True})
            return httpx.Response(200, text="not-valid-json")

        _patch_ml_transport(monkeypatch, bad_json_handler)
        assert (
            client.post(
                "/api/ai/research/predict/food",
                json={"override_features": valid_features},
                headers=auth_headers,
            ).status_code
            == 502
        )

        assert db_session.query(AiPrediction).count() == 0
