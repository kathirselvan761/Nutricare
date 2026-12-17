from datetime import datetime, timezone
from uuid import UUID

from app.dependencies import hash_password
from app.models import (
    AiPrediction,
    PatientFoodLog,
    PatientQuarterlyHealthSnapshot,
    PatientWeeklyCompliance,
    User,
)


class TestDoctorPatientResearchAndHistoryAccess:
    """Security and integration tests for Doctor Portal read-only patient data."""

    def test_assigned_doctor_reads_historical_and_ai_research_while_others_blocked(
        self, client, db_session
    ):
        admin = User(
            full_name="V7 Admin",
            email="v7_admin@nutricare.ai",
            password_hash=hash_password("AdminPass123!"),
            role="admin",
            is_active=True,
        )
        db_session.add(admin)
        db_session.commit()

        # Register Patient + seed historical & Food AI research records
        p_reg = client.post(
            "/api/auth/register",
            json={
                "full_name": "Patient Seven",
                "email": "v7_patient@example.com",
                "password": "PatPass12!",
            },
        )
        patient_id = p_reg.json()["patient_id"]
        patient_uuid = UUID(patient_id)
        patient_headers = {"Authorization": f"Bearer {p_reg.json()['access_token']}"}

        now = datetime.now(timezone.utc)
        db_session.add_all([
            PatientFoodLog(
                patient_id=patient_uuid,
                food_name="khichdi",
                cuisine_type="north_indian",
                meal_category="lunch",
                consumed_at=now,
            ),
            PatientWeeklyCompliance(
                patient_id=patient_uuid,
                iso_year=2026,
                week_of_year=50,
                month=12,
                health_compliance_rate=0.85,
            ),
            PatientQuarterlyHealthSnapshot(
                patient_id=patient_uuid,
                snapshot_year=2026,
                quarter=4,
                current_bmi=22.5,
                health_trend="stable",
            ),
            AiPrediction(
                patient_id=patient_uuid,
                model_name="food_recommendation",
                model_version="1.0",
                input_snapshot={"dish_name": "khichdi"},
                prediction_result={"prediction": 1, "class_probabilities": {"0": 0.2, "1": 0.8}},
                prediction_status="success",
                execution_time=0.1,
                created_at=now,
            ),
            AiPrediction(
                patient_id=patient_uuid,
                model_name="health_trend",
                model_version="1.0",
                input_snapshot={"quarter": 4},
                prediction_result={"prediction": 2},
                prediction_status="success",
                execution_time=0.1,
                created_at=now,
            ),
        ])
        db_session.commit()

        # Register Doctor 1 (approved & assigned) and Doctor 2 (approved, unassigned) and Doctor 3 (pending)
        d1_id = client.post(
            "/api/doctors/register",
            json={
                "full_name": "Dr. V7 One",
                "email": "v7_doc1@example.com",
                "password": "DoctorPass123!",
                "qualification": "MBBS",
                "specialization": "Nutrition",
                "license_number": "LIC-V7-001",
            },
        ).json()["doctor_id"]
        d2_id = client.post(
            "/api/doctors/register",
            json={
                "full_name": "Dr. V7 Two",
                "email": "v7_doc2@example.com",
                "password": "DoctorPass123!",
                "qualification": "MBBS",
                "specialization": "Nutrition",
                "license_number": "LIC-V7-002",
            },
        ).json()["doctor_id"]
        d3_reg = client.post(
            "/api/doctors/register",
            json={
                "full_name": "Dr. V7 Pending",
                "email": "v7_doc3@example.com",
                "password": "DoctorPass123!",
                "qualification": "MBBS",
                "specialization": "Nutrition",
                "license_number": "LIC-V7-003",
            },
        )
        pending_doc_headers = {"Authorization": f"Bearer {d3_reg.json()['access_token']}"}

        admin_token = client.post(
            "/api/admin/login",
            json={"email": "v7_admin@nutricare.ai", "password": "AdminPass123!"},
        ).json()["access_token"]
        admin_headers = {"Authorization": f"Bearer {admin_token}"}

        client.post(f"/api/admin/doctors/{d1_id}/approve", headers=admin_headers)
        client.post(f"/api/admin/doctors/{d2_id}/approve", headers=admin_headers)
        client.post(
            f"/api/admin/patients/{patient_id}/assign-doctor",
            json={"doctor_id": d1_id},
            headers=admin_headers,
        )

        d1_token = client.post(
            "/api/doctors/login",
            json={"email": "v7_doc1@example.com", "password": "DoctorPass123!"},
        ).json()["access_token"]
        d1_headers = {"Authorization": f"Bearer {d1_token}"}

        d2_token = client.post(
            "/api/doctors/login",
            json={"email": "v7_doc2@example.com", "password": "DoctorPass123!"},
        ).json()["access_token"]
        d2_headers = {"Authorization": f"Bearer {d2_token}"}

        # Assigned doctor reads food-logs, compliance, health-snapshots, and Food AI research predictions
        assert len(client.get(f"/api/doctors/patients/{patient_id}/food-logs", headers=d1_headers).json()) == 1
        assert len(client.get(f"/api/doctors/patients/{patient_id}/compliance-history", headers=d1_headers).json()) == 1
        assert len(client.get(f"/api/doctors/patients/{patient_id}/health-snapshots", headers=d1_headers).json()) == 1

        ai_res = client.get(
            f"/api/doctors/patients/{patient_id}/ai-research/food-predictions",
            headers=d1_headers,
        )
        assert ai_res.status_code == 200
        ai_body = ai_res.json()
        assert ai_body["total"] == 1  # Only food_recommendation, excludes health_trend
        assert ai_body["items"][0]["predicted_class"] == 1
        assert ai_body["items"][0]["research_only"] is True
        assert ai_body["items"][0]["clinical_use_allowed"] is False
        assert "input_snapshot" not in ai_body["items"][0]

        # Unassigned doctor -> 403
        assert (
            client.get(
                f"/api/doctors/patients/{patient_id}/ai-research/food-predictions",
                headers=d2_headers,
            ).status_code
            == 403
        )
        # Pending doctor -> 403
        assert (
            client.get(
                f"/api/doctors/patients/{patient_id}/ai-research/food-predictions",
                headers=pending_doc_headers,
            ).status_code
            == 403
        )
        # Patient -> 403 on doctor-only endpoint
        assert (
            client.get(
                f"/api/doctors/patients/{patient_id}/ai-research/food-predictions",
                headers=patient_headers,
            ).status_code
            == 403
        )

        # Reassign patient to Doctor 2 -> Doctor 1 now gets 403
        client.post(
            f"/api/admin/patients/{patient_id}/assign-doctor",
            json={"doctor_id": d2_id},
            headers=admin_headers,
        )
        assert (
            client.get(
                f"/api/doctors/patients/{patient_id}/ai-research/food-predictions",
                headers=d1_headers,
            ).status_code
            == 403
        )
        assert (
            client.get(
                f"/api/doctors/patients/{patient_id}/ai-research/food-predictions",
                headers=d2_headers,
            ).status_code
            == 200
        )

    def test_food_prediction_history_extracts_candidate_dish_safely(
        self, client, db_session
    ):
        admin = User(
            full_name="V12 Admin",
            email="v12_admin@nutricare.ai",
            password_hash=hash_password("AdminPass123!"),
            role="admin",
            is_active=True,
        )
        db_session.add(admin)
        db_session.commit()
        admin_headers = {
            "Authorization": f"Bearer {client.post('/api/admin/login', json={'email': 'v12_admin@nutricare.ai', 'password': 'AdminPass123!'}).json()['access_token']}"
        }

        p_reg = client.post(
            "/api/auth/register",
            json={
                "full_name": "Patient Twelve",
                "email": "v12_patient@example.com",
                "password": "PatPass12!",
            },
        )
        patient_id = p_reg.json()["patient_id"]
        patient_uuid = UUID(patient_id)
        patient_headers = {"Authorization": f"Bearer {p_reg.json()['access_token']}"}

        d_reg = client.post(
            "/api/doctors/register",
            json={
                "full_name": "Dr. V12",
                "email": "v12_doc@example.com",
                "password": "DoctorPass123!",
                "qualification": "MD",
                "specialization": "Nutrition",
                "license_number": "LIC-V12-001",
            },
        )
        doc_id = d_reg.json()["doctor_id"]
        client.post(f"/api/admin/doctors/{doc_id}/approve", headers=admin_headers)
        doc_headers = {
            "Authorization": f"Bearer {client.post('/api/doctors/login', json={'email': 'v12_doc@example.com', 'password': 'DoctorPass123!'}).json()['access_token']}"
        }
        client.post(
            f"/api/admin/patients/{patient_id}/assign-doctor",
            json={"doctor_id": doc_id},
            headers=admin_headers,
        )

        now = datetime.now(timezone.utc)
        db_session.add_all([
            AiPrediction(
                patient_id=patient_uuid,
                model_name="food_recommendation",
                model_version="1.0",
                input_snapshot={
                    "dish_name": "khichdi",
                    "cuisine_type": "north_indian",
                    "age": 34,
                    "has_hypertension": 1,
                },
                prediction_result={"prediction": 1, "class_probabilities": {"0": 0.2, "1": 0.8}},
                prediction_status="success",
                execution_time=0.05,
                created_at=now,
            ),
            AiPrediction(
                patient_id=patient_uuid,
                model_name="food_recommendation",
                model_version="1.0",
                input_snapshot={"age": 34},
                prediction_result={"prediction": 0, "class_probabilities": {"0": 0.7, "1": 0.3}},
                prediction_status="success",
                execution_time=0.05,
                created_at=now,
            ),
        ])
        db_session.commit()

        for url, hdrs in [
            (f"/api/doctors/patients/{patient_id}/ai-research/food-predictions", doc_headers),
            ("/api/ai/research/predictions", patient_headers),
        ]:
            res = client.get(url, headers=hdrs)
            assert res.status_code == 200
            items = res.json()["items"]
            assert len(items) == 2

            with_dish = next(i for i in items if i["predicted_class"] == 1)
            assert with_dish["dish_name"] == "khichdi"
            assert with_dish["cuisine_type"] == "north_indian"
            assert "input_snapshot" not in with_dish
            assert "age" not in with_dish
            assert "has_hypertension" not in with_dish

            without_dish = next(i for i in items if i["predicted_class"] == 0)
            assert without_dish["dish_name"] is None
            assert without_dish["cuisine_type"] is None
            assert "input_snapshot" not in without_dish
