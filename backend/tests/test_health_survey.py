import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.models import HealthSurvey


@pytest.fixture
def valid_health_survey_payload(sample_patient):
    return {
        "patient_id": str(sample_patient.id),
        "age": 42,
        "gender": "Female",
        "height_cm": 165.5,
        "weight_kg": 68.0,
        "waist_cm": 82.0,
        "diagnosed_conditions": ["Diabetes", "Hypertension"],
        "other_conditions": None,
        "disease_duration": "1-5 years",
        "medications": ["Metformin 500mg", "Amlodipine 5mg"],
        "family_history": "Father had Type 2 Diabetes",
        "activity_level": "Moderately Active",
        "smoking_status": "Non-smoker",
    }


class TestCreateHealthSurvey:
    """Tests for POST /api/health-surveys/"""

    def test_create_health_survey_success(
        self,
        client,
        db_session,
        sample_patient,
        auth_headers,
        valid_health_survey_payload,
    ):
        res = client.post(
            "/api/health-surveys/",
            json=valid_health_survey_payload,
            headers=auth_headers,
        )
        assert res.status_code == 200
        data = res.json()
        assert uuid.UUID(data["id"])
        assert data["patient_id"] == str(sample_patient.id)
        assert data["age"] == 42
        assert data["gender"] == "Female"
        assert data["height_cm"] == 165.5
        assert data["weight_kg"] == 68.0
        assert data["waist_cm"] == 82.0
        assert data["diagnosed_conditions"] == ["Diabetes", "Hypertension"]
        assert data["medications"] == ["Metformin 500mg", "Amlodipine 5mg"]
        assert data["activity_level"] == "Moderately Active"

        db_record = (
            db_session.query(HealthSurvey)
            .filter(HealthSurvey.patient_id == sample_patient.id)
            .first()
        )
        assert db_record is not None
        assert str(db_record.id) == data["id"]

    def test_create_health_survey_ignores_spoofed_patient_id(
        self, client, sample_patient, auth_headers, valid_health_survey_payload
    ):
        spoofed = str(uuid.uuid4())
        valid_health_survey_payload["patient_id"] = spoofed

        res = client.post(
            "/api/health-surveys/",
            json=valid_health_survey_payload,
            headers=auth_headers,
        )
        assert res.status_code == 200
        assert res.json()["patient_id"] == str(sample_patient.id)
        assert res.json()["patient_id"] != spoofed

    def test_create_health_survey_missing_token_returns_401(
        self, client, valid_health_survey_payload
    ):
        res = client.post("/api/health-surveys/", json=valid_health_survey_payload)
        assert res.status_code == 401

    @pytest.mark.parametrize(
        "invalid_fields",
        [
            {"age": 0},
            {"age": 125},
            {"height_cm": 30.0},
            {"weight_kg": 5.0},
            {"waist_cm": 15.0},
            {"diagnosed_conditions": "Diabetes"},
        ],
    )
    def test_create_health_survey_invalid_data(
        self, client, auth_headers, valid_health_survey_payload, invalid_fields
    ):
        valid_health_survey_payload.update(invalid_fields)
        res = client.post(
            "/api/health-surveys/",
            json=valid_health_survey_payload,
            headers=auth_headers,
        )
        assert res.status_code == 422


class TestGetHealthSurvey:
    """Tests for GET /api/health-surveys/{patient_id}"""

    def test_get_health_survey_success(
        self, client, sample_patient, auth_headers, valid_health_survey_payload
    ):
        create_res = client.post(
            "/api/health-surveys/",
            json=valid_health_survey_payload,
            headers=auth_headers,
        )
        assert create_res.status_code == 200

        get_res = client.get(
            f"/api/health-surveys/{sample_patient.id}", headers=auth_headers
        )
        assert get_res.status_code == 200
        data = get_res.json()
        assert data["id"] == create_res.json()["id"]
        assert data["age"] == 42
        assert data["medications"] == ["Metformin 500mg", "Amlodipine 5mg"]

    def test_get_health_survey_returns_latest(
        self, client, db_session, sample_patient, auth_headers
    ):
        now = datetime.now(timezone.utc)
        older = HealthSurvey(
            patient_id=sample_patient.id,
            age=40,
            gender="Male",
            height_cm=175.0,
            weight_kg=80.0,
            diagnosed_conditions=["Obesity"],
            medications=[],
            created_at=now - timedelta(days=1),
        )
        newer = HealthSurvey(
            patient_id=sample_patient.id,
            age=41,
            gender="Male",
            height_cm=175.0,
            weight_kg=76.0,
            diagnosed_conditions=["None"],
            medications=["Vitamin D"],
            created_at=now,
        )
        db_session.add_all([older, newer])
        db_session.commit()

        res = client.get(
            f"/api/health-surveys/{sample_patient.id}", headers=auth_headers
        )
        assert res.status_code == 200
        assert res.json()["age"] == 41
        assert res.json()["weight_kg"] == 76.0

    def test_get_health_survey_missing_record(self, client, sample_patient, auth_headers):
        res = client.get(
            f"/api/health-surveys/{sample_patient.id}", headers=auth_headers
        )
        assert res.status_code == 404
        assert res.json()["detail"] == "Health survey not found"

    def test_get_health_survey_other_patient_forbidden(self, client, auth_headers):
        res = client.get(f"/api/health-surveys/{uuid.uuid4()}", headers=auth_headers)
        assert res.status_code == 403

    def test_get_health_survey_missing_token_returns_401(self, client, sample_patient):
        res = client.get(f"/api/health-surveys/{sample_patient.id}")
        assert res.status_code == 401


class TestUpdateHealthSurvey:
    """Tests for PUT /api/health-surveys/{patient_id}"""

    def test_update_health_survey_partial_and_persisted(
        self,
        client,
        db_session,
        sample_patient,
        auth_headers,
        valid_health_survey_payload,
    ):
        create_res = client.post(
            "/api/health-surveys/",
            json=valid_health_survey_payload,
            headers=auth_headers,
        )
        assert create_res.status_code == 200

        put_res = client.put(
            f"/api/health-surveys/{sample_patient.id}",
            json={"weight_kg": 64.5, "activity_level": "Very Active"},
            headers=auth_headers,
        )
        assert put_res.status_code == 200
        updated = put_res.json()
        assert updated["weight_kg"] == 64.5
        assert updated["activity_level"] == "Very Active"
        # Omitted fields preserved
        assert updated["age"] == 42
        assert updated["diagnosed_conditions"] == ["Diabetes", "Hypertension"]
        assert updated["medications"] == ["Metformin 500mg", "Amlodipine 5mg"]

        db_session.expire_all()
        db_record = (
            db_session.query(HealthSurvey)
            .filter(HealthSurvey.patient_id == sample_patient.id)
            .first()
        )
        assert float(db_record.weight_kg) == 64.5
        assert db_record.activity_level == "Very Active"

    def test_update_health_survey_missing_record(
        self, client, sample_patient, auth_headers
    ):
        res = client.put(
            f"/api/health-surveys/{sample_patient.id}",
            json={"weight_kg": 70.0},
            headers=auth_headers,
        )
        assert res.status_code == 404

    def test_update_health_survey_other_patient_forbidden(self, client, auth_headers):
        res = client.put(
            f"/api/health-surveys/{uuid.uuid4()}",
            json={"weight_kg": 70.0},
            headers=auth_headers,
        )
        assert res.status_code == 403

    def test_update_health_survey_patient_id_mismatch(
        self, client, sample_patient, auth_headers, valid_health_survey_payload
    ):
        client.post(
            "/api/health-surveys/",
            json=valid_health_survey_payload,
            headers=auth_headers,
        )

        res = client.put(
            f"/api/health-surveys/{sample_patient.id}",
            json={"patient_id": str(uuid.uuid4()), "weight_kg": 65.0},
            headers=auth_headers,
        )
        assert res.status_code == 422

    def test_update_health_survey_invalid_data(
        self, client, sample_patient, auth_headers, valid_health_survey_payload
    ):
        client.post(
            "/api/health-surveys/",
            json=valid_health_survey_payload,
            headers=auth_headers,
        )

        res = client.put(
            f"/api/health-surveys/{sample_patient.id}",
            json={"age": 999},
            headers=auth_headers,
        )
        assert res.status_code == 422
