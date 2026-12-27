from datetime import datetime, timezone
from uuid import UUID

from app import config
from app.dependencies import hash_password
from app.models import (
    AiPrediction,
    Doctor,
    DoctorPatientAssignment,
    User,
)


def _create_approved_doctor(client, db_session, email: str = "research_doc@example.com"):
    doc_user = User(
        full_name="Dr. Research",
        email=email,
        password_hash=hash_password("DocPass123!"),
        role="doctor",
        is_active=True,
    )
    db_session.add(doc_user)
    db_session.flush()

    doctor = Doctor(
        user_id=doc_user.id,
        qualification="MBBS, MD",
        specialization="Clinical Nutrition",
        license_number=f"LIC-{doc_user.id.hex[:8]}",
        verification_status="approved",
    )
    db_session.add(doctor)
    db_session.commit()

    login_res = client.post(
        "/api/doctors/login",
        json={"email": email, "password": "DocPass123!"},
    )
    assert login_res.status_code == 200, login_res.text
    token = login_res.json()["access_token"]
    return doc_user, doctor, {"Authorization": f"Bearer {token}"}


def _assign_patient(db_session, doctor_id: UUID, patient_id: UUID):
    assignment = DoctorPatientAssignment(
        doctor_id=doctor_id,
        patient_id=patient_id,
        status="active",
    )
    db_session.add(assignment)
    db_session.commit()


class TestSyntheticFoodResearchPredictor:
    """Tests for synthetic-only Food Recommendation ML research integration."""

    def test_requires_authentication(self, client):
        assert client.get("/api/ai/research/food-catalog").status_code == 401
        assert (
            client.post(
                "/api/ai/research/food-prediction",
                json={
                    "synthetic_data": True,
                    "dish_name": "aloo gobi",
                    "cuisine_type": "north_indian",
                },
            ).status_code
            == 401
        )

    def test_food_catalog_returns_verified_candidates(self, client, db_session):
        _, _, doc_headers = _create_approved_doctor(client, db_session, "catalog_doc@example.com")
        res = client.get("/api/ai/research/food-catalog", headers=doc_headers)
        assert res.status_code == 200
        body = res.json()
        assert body["research_only"] is True
        assert "aloo gobi" in body["dish_names"]
        assert len(body["dish_names"]) == 58
        assert "north_indian" in body["cuisine_types"]
        assert len(body["cuisine_types"]) == 12
        assert len(body["synthetic_profiles"]) >= 1

    def test_real_model_prediction_executes_and_persists_for_assigned_doctor(
        self, client, db_session, sample_patient
    ):
        _, doctor, doc_headers = _create_approved_doctor(
            client, db_session, "assigned_doc@example.com"
        )
        _assign_patient(db_session, doctor.id, sample_patient.id)

        # Confirm global general ML_RESEARCH_INFERENCE_ENABLED remains false
        assert config.ML_RESEARCH_INFERENCE_ENABLED is False

        res = client.post(
            "/api/ai/research/food-prediction",
            headers=doc_headers,
            json={
                "patient_id": str(sample_patient.id),
                "synthetic_data": True,
                "dish_name": "aloo gobi",
                "cuisine_type": "ambiguous",
                "synthetic_profile_id": "default_research_profile",
            },
        )
        assert res.status_code == 200, res.text
        body = res.json()

        assert body["model_name"] == "food_recommendation"
        assert body["dish_name"] == "aloo gobi"
        assert body["cuisine_type"] == "ambiguous"
        assert body["predicted_class"] in (0, 1)
        assert body["predicted_label"] in ("ordered", "not_ordered")
        assert abs(sum(body["class_probabilities"].values()) - 1.0) < 1e-4
        assert body["synthetic_data"] is True
        assert body["research_only"] is True
        assert body["clinical_use_allowed"] is False
        assert body["patient_consumption_allowed"] is False
        assert "input_snapshot" not in body

        # Persisted in ai_predictions
        saved = (
            db_session.query(AiPrediction)
            .filter(AiPrediction.id == UUID(body["prediction_id"]))
            .first()
        )
        assert saved is not None
        assert saved.patient_id == sample_patient.id
        assert saved.prediction_status == "success"

        # History endpoint for assigned doctor reflects the new prediction
        hist_res = client.get(
            f"/api/doctors/patients/{sample_patient.id}/ai-research/food-predictions",
            headers=doc_headers,
        )
        assert hist_res.status_code == 200
        hist = hist_res.json()
        assert hist["total"] == 1
        assert hist["items"][0]["prediction_id"] == body["prediction_id"]
        assert hist["items"][0]["dish_name"] == "aloo gobi"
        assert hist["items"][0]["cuisine_type"] == "ambiguous"

    def test_all_synthetic_profiles_validate_and_execute_real_model(
        self, client, db_session, sample_patient
    ):
        from app.services.food_research_predictor import (
            _SYNTHETIC_PROFILES,
            build_synthetic_food_features,
        )

        _, doctor, doc_headers = _create_approved_doctor(
            client, db_session, "all_profiles_doc@example.com"
        )
        _assign_patient(db_session, doctor.id, sample_patient.id)

        assert "default_research_profile" in _SYNTHETIC_PROFILES
        assert "vegetarian_weight_loss_profile" in _SYNTHETIC_PROFILES

        test_cases = [
            ("default_research_profile", "aloo gobi", "ambiguous"),
            ("vegetarian_weight_loss_profile", "dal makhani", "north_indian"),
        ]
        for profile_id, dish_name, cuisine_type in test_cases:
            features = build_synthetic_food_features(
                dish_name=dish_name,
                cuisine_type=cuisine_type,
                synthetic_profile_id=profile_id,
            )
            assert len(features) == 28

            res = client.post(
                "/api/ai/research/food-prediction",
                headers=doc_headers,
                json={
                    "patient_id": str(sample_patient.id),
                    "synthetic_data": True,
                    "dish_name": dish_name,
                    "cuisine_type": cuisine_type,
                    "synthetic_profile_id": profile_id,
                },
            )
            assert res.status_code == 200, f"{profile_id} failed: {res.text}"
            body = res.json()
            assert body["predicted_class"] in (0, 1)
            assert set(body["class_probabilities"].keys()) == {"0", "1"}
            assert abs(sum(body["class_probabilities"].values()) - 1.0) < 1e-4

        hist_res = client.get(
            f"/api/doctors/patients/{sample_patient.id}/ai-research/food-predictions",
            headers=doc_headers,
        )
        assert hist_res.status_code == 200
        assert hist_res.json()["total"] == 2

    def test_unassigned_doctor_and_patient_cross_access_blocked(
        self, client, db_session, sample_patient, auth_headers
    ):
        _, _, unassigned_headers = _create_approved_doctor(
            client, db_session, "unassigned_doc@example.com"
        )
        res = client.post(
            "/api/ai/research/food-prediction",
            headers=unassigned_headers,
            json={
                "patient_id": str(sample_patient.id),
                "synthetic_data": True,
                "dish_name": "aloo gobi",
                "cuisine_type": "ambiguous",
            },
        )
        assert res.status_code == 403

        # Patient trying to target another UUID -> 403
        res2 = client.post(
            "/api/ai/research/food-prediction",
            headers=auth_headers,
            json={
                "patient_id": "11111111-1111-1111-1111-111111111111",
                "synthetic_data": True,
                "dish_name": "aloo gobi",
                "cuisine_type": "ambiguous",
            },
        )
        assert res2.status_code == 403

    def test_rejects_non_synthetic_patient_data_attempt(
        self, client, db_session, sample_patient
    ):
        _, doctor, doc_headers = _create_approved_doctor(
            client, db_session, "nonsynth_doc@example.com"
        )
        _assign_patient(db_session, doctor.id, sample_patient.id)

        res = client.post(
            "/api/ai/research/food-prediction",
            headers=doc_headers,
            json={
                "patient_id": str(sample_patient.id),
                "synthetic_data": False,
                "dish_name": "aloo gobi",
                "cuisine_type": "ambiguous",
            },
        )
        assert res.status_code == 403

    def test_rejects_invalid_dish_cuisine_profile_and_feature_overrides(
        self, client, db_session, sample_patient
    ):
        _, doctor, doc_headers = _create_approved_doctor(
            client, db_session, "invalid_doc@example.com"
        )
        _assign_patient(db_session, doctor.id, sample_patient.id)

        # Invalid dish
        assert (
            client.post(
                "/api/ai/research/food-prediction",
                headers=doc_headers,
                json={
                    "patient_id": str(sample_patient.id),
                    "synthetic_data": True,
                    "dish_name": "unknown_fake_dish",
                    "cuisine_type": "ambiguous",
                },
            ).status_code
            == 422
        )

        # Invalid cuisine
        assert (
            client.post(
                "/api/ai/research/food-prediction",
                headers=doc_headers,
                json={
                    "patient_id": str(sample_patient.id),
                    "synthetic_data": True,
                    "dish_name": "aloo gobi",
                    "cuisine_type": "martian_cuisine",
                },
            ).status_code
            == 422
        )

        # Invalid synthetic_profile_id
        assert (
            client.post(
                "/api/ai/research/food-prediction",
                headers=doc_headers,
                json={
                    "patient_id": str(sample_patient.id),
                    "synthetic_data": True,
                    "dish_name": "aloo gobi",
                    "cuisine_type": "ambiguous",
                    "synthetic_profile_id": "nonexistent_profile",
                },
            ).status_code
            == 422
        )

        # Out-of-range numeric override
        assert (
            client.post(
                "/api/ai/research/food-prediction",
                headers=doc_headers,
                json={
                    "patient_id": str(sample_patient.id),
                    "synthetic_data": True,
                    "dish_name": "aloo gobi",
                    "cuisine_type": "ambiguous",
                    "feature_overrides": {"hour_sin": 2.5},
                },
            ).status_code
            == 422
        )

        # Unsupported categorical override
        assert (
            client.post(
                "/api/ai/research/food-prediction",
                headers=doc_headers,
                json={
                    "patient_id": str(sample_patient.id),
                    "synthetic_data": True,
                    "dish_name": "aloo gobi",
                    "cuisine_type": "ambiguous",
                    "feature_overrides": {"allergies": "invalid_allergen"},
                },
            ).status_code
            == 422
        )

    def test_disabled_synthetic_research_flag_returns_503(
        self, client, db_session, sample_patient, monkeypatch
    ):
        _, doctor, doc_headers = _create_approved_doctor(
            client, db_session, "disabled_doc@example.com"
        )
        _assign_patient(db_session, doctor.id, sample_patient.id)

        monkeypatch.setattr(config, "ML_SYNTHETIC_FOOD_RESEARCH_ENABLED", False)
        res = client.post(
            "/api/ai/research/food-prediction",
            headers=doc_headers,
            json={
                "patient_id": str(sample_patient.id),
                "synthetic_data": True,
                "dish_name": "aloo gobi",
                "cuisine_type": "ambiguous",
            },
        )
        assert res.status_code == 503
