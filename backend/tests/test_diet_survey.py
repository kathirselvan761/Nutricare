import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.models import DietSurvey


class TestCreateDietSurvey:
    """Tests for POST /api/diet-surveys/"""

    def test_create_diet_survey_success(
        self, client, db_session, sample_patient, auth_headers, valid_survey_payload
    ):
        response = client.post(
            "/api/diet-surveys/", json=valid_survey_payload, headers=auth_headers
        )

        assert response.status_code == 200
        data = response.json()
        assert uuid.UUID(data["id"])
        assert data["patient_id"] == str(sample_patient.id)
        assert data["food_preference"] == "Vegetarian"
        assert data["allergies"] == ["peanuts", "shellfish"]
        assert data["dietary_restrictions"] == ["gluten-free"]
        assert data["meals_per_day"] == 3
        assert data["water_intake_ml"] == 2500
        assert data["breakfast"] == {"foods": ["oatmeal", "berries"]}
        assert data["lunch"] == {"foods": ["quinoa salad", "chickpeas"]}
        assert data["dinner"] == {"foods": ["lentil soup", "steamed vegetables"]}
        assert data["snacks"] == {"foods": ["almonds", "apple"]}
        assert data["food_consumption"] == {"vegetables": "daily", "sugar": "low"}
        assert data["additional_notes"] == "Prefers warm meals in the evening."

        db_record = (
            db_session.query(DietSurvey)
            .filter(DietSurvey.patient_id == sample_patient.id)
            .first()
        )
        assert db_record is not None
        assert str(db_record.id) == data["id"]
        assert db_record.food_preference == "Vegetarian"

    def test_create_diet_survey_minimal_payload_without_patient_id(
        self, client, sample_patient, auth_headers
    ):
        response = client.post("/api/diet-surveys/", json={}, headers=auth_headers)

        assert response.status_code == 200
        data = response.json()
        assert data["patient_id"] == str(sample_patient.id)
        assert data["allergies"] == []
        assert data["dietary_restrictions"] == []
        assert data["food_preference"] is None
        assert data["meals_per_day"] is None
        assert data["water_intake_ml"] is None

    def test_create_diet_survey_ignores_client_patient_id(
        self, client, sample_patient, auth_headers, valid_survey_payload
    ):
        spoofed_id = str(uuid.uuid4())
        valid_survey_payload["patient_id"] = spoofed_id
        response = client.post(
            "/api/diet-surveys/", json=valid_survey_payload, headers=auth_headers
        )

        assert response.status_code == 200
        assert response.json()["patient_id"] == str(sample_patient.id)
        assert response.json()["patient_id"] != spoofed_id

    def test_create_diet_survey_invalid_patient_uuid(
        self, client, auth_headers, valid_survey_payload
    ):
        valid_survey_payload["patient_id"] = "not-a-valid-uuid"
        response = client.post(
            "/api/diet-surveys/", json=valid_survey_payload, headers=auth_headers
        )

        assert response.status_code == 422

    @pytest.mark.parametrize(
        "invalid_updates",
        [
            {"meals_per_day": 0},
            {"meals_per_day": 11},
            {"water_intake_ml": -100},
            {"allergies": "peanuts"},
            {"breakfast": {"foods": "not-a-list"}},
        ],
    )
    def test_create_diet_survey_invalid_data(
        self, client, auth_headers, valid_survey_payload, invalid_updates
    ):
        valid_survey_payload.update(invalid_updates)
        response = client.post(
            "/api/diet-surveys/", json=valid_survey_payload, headers=auth_headers
        )

        assert response.status_code == 422


class TestGetDietSurvey:
    """Tests for GET /api/diet-surveys/{patient_id}"""

    def test_get_diet_survey_success(
        self, client, sample_patient, auth_headers, valid_survey_payload
    ):
        create_res = client.post(
            "/api/diet-surveys/", json=valid_survey_payload, headers=auth_headers
        )
        assert create_res.status_code == 200
        created = create_res.json()

        get_res = client.get(
            f"/api/diet-surveys/{sample_patient.id}", headers=auth_headers
        )
        assert get_res.status_code == 200
        data = get_res.json()
        assert data["id"] == created["id"]
        assert data["patient_id"] == str(sample_patient.id)
        assert data["food_preference"] == "Vegetarian"
        assert data["allergies"] == ["peanuts", "shellfish"]

    def test_get_diet_survey_returns_latest(
        self, client, db_session, sample_patient, auth_headers
    ):
        now = datetime.now(timezone.utc)
        older = DietSurvey(
            patient_id=sample_patient.id,
            food_preference="Keto",
            allergies=[],
            dietary_restrictions=[],
            meals_per_day=2,
            created_at=now - timedelta(days=1),
        )
        newer = DietSurvey(
            patient_id=sample_patient.id,
            food_preference="Mediterranean",
            allergies=["dairy"],
            dietary_restrictions=[],
            meals_per_day=4,
            created_at=now,
        )
        db_session.add_all([older, newer])
        db_session.commit()

        response = client.get(
            f"/api/diet-surveys/{sample_patient.id}", headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert data["food_preference"] == "Mediterranean"
        assert data["meals_per_day"] == 4

    def test_get_diet_survey_missing_record(self, client, sample_patient, auth_headers):
        response = client.get(
            f"/api/diet-surveys/{sample_patient.id}", headers=auth_headers
        )

        assert response.status_code == 404
        assert response.json()["detail"] == "Dietary survey not found"

    def test_get_diet_survey_other_patient_forbidden(self, client, auth_headers):
        response = client.get(f"/api/diet-surveys/{uuid.uuid4()}", headers=auth_headers)

        assert response.status_code == 403

    def test_get_diet_survey_invalid_patient_id(self, client, auth_headers):
        response = client.get(
            "/api/diet-surveys/invalid-uuid-format", headers=auth_headers
        )

        assert response.status_code == 422


class TestUpdateDietSurvey:
    """Tests for PUT /api/diet-surveys/{patient_id}"""

    def test_update_diet_survey_success_and_persisted(
        self, client, db_session, sample_patient, auth_headers, valid_survey_payload
    ):
        create_res = client.post(
            "/api/diet-surveys/", json=valid_survey_payload, headers=auth_headers
        )
        assert create_res.status_code == 200

        update_payload = {
            "patient_id": str(sample_patient.id),
            "food_preference": "Vegan",
            "allergies": ["soy"],
            "dietary_restrictions": ["low-sodium"],
            "meals_per_day": 4,
            "water_intake_ml": 3000,
            "breakfast": {"foods": ["smoothie bowl"]},
            "lunch": {"foods": ["tofu stir-fry"]},
            "dinner": {"foods": ["vegetable curry"]},
            "snacks": {"foods": ["walnuts"]},
            "food_consumption": {"vegetables": "twice daily", "sugar": "none"},
            "additional_notes": "Updated diet plan.",
        }

        put_res = client.put(
            f"/api/diet-surveys/{sample_patient.id}",
            json=update_payload,
            headers=auth_headers,
        )
        assert put_res.status_code == 200
        updated = put_res.json()
        assert updated["food_preference"] == "Vegan"
        assert updated["allergies"] == ["soy"]
        assert updated["meals_per_day"] == 4
        assert updated["water_intake_ml"] == 3000
        assert updated["additional_notes"] == "Updated diet plan."

        get_res = client.get(
            f"/api/diet-surveys/{sample_patient.id}", headers=auth_headers
        )
        assert get_res.status_code == 200
        fetched = get_res.json()
        assert fetched["food_preference"] == "Vegan"
        assert fetched["allergies"] == ["soy"]
        assert fetched["meals_per_day"] == 4
        assert fetched["water_intake_ml"] == 3000

        db_session.expire_all()
        db_record = (
            db_session.query(DietSurvey)
            .filter(DietSurvey.patient_id == sample_patient.id)
            .order_by(DietSurvey.created_at.desc())
            .first()
        )
        assert db_record is not None
        assert db_record.food_preference == "Vegan"
        assert db_record.water_intake_ml == 3000

    def test_update_diet_survey_missing_record(
        self, client, sample_patient, auth_headers, valid_survey_payload
    ):
        response = client.put(
            f"/api/diet-surveys/{sample_patient.id}",
            json=valid_survey_payload,
            headers=auth_headers,
        )
        assert response.status_code == 404

    def test_update_diet_survey_other_patient_forbidden(
        self, client, auth_headers, valid_survey_payload
    ):
        other_id = uuid.uuid4()
        valid_survey_payload["patient_id"] = str(other_id)
        response = client.put(
            f"/api/diet-surveys/{other_id}",
            json=valid_survey_payload,
            headers=auth_headers,
        )
        assert response.status_code == 403

    def test_update_diet_survey_invalid_patient_id(
        self, client, auth_headers, valid_survey_payload
    ):
        response = client.put(
            "/api/diet-surveys/not-a-uuid",
            json=valid_survey_payload,
            headers=auth_headers,
        )
        assert response.status_code == 422

    def test_update_diet_survey_invalid_data(
        self, client, sample_patient, auth_headers, valid_survey_payload
    ):
        client.post(
            "/api/diet-surveys/", json=valid_survey_payload, headers=auth_headers
        )

        invalid_payload = dict(valid_survey_payload)
        invalid_payload["meals_per_day"] = 99
        invalid_payload["water_intake_ml"] = -50

        response = client.put(
            f"/api/diet-surveys/{sample_patient.id}",
            json=invalid_payload,
            headers=auth_headers,
        )
        assert response.status_code == 422

    def test_update_diet_survey_partial_update_preserves_unchanged_fields(
        self, client, db_session, sample_patient, auth_headers, valid_survey_payload
    ):
        create_res = client.post(
            "/api/diet-surveys/", json=valid_survey_payload, headers=auth_headers
        )
        assert create_res.status_code == 200
        created = create_res.json()

        partial_payload = {
            "water_intake_ml": 3200,
            "additional_notes": "Increased water goal.",
        }
        put_res = client.put(
            f"/api/diet-surveys/{sample_patient.id}",
            json=partial_payload,
            headers=auth_headers,
        )
        assert put_res.status_code == 200
        updated = put_res.json()

        assert updated["water_intake_ml"] == 3200
        assert updated["additional_notes"] == "Increased water goal."
        assert updated["id"] == created["id"]
        assert updated["food_preference"] == "Vegetarian"
        assert updated["allergies"] == ["peanuts", "shellfish"]
        assert updated["dietary_restrictions"] == ["gluten-free"]
        assert updated["meals_per_day"] == 3
        assert updated["breakfast"] == {"foods": ["oatmeal", "berries"]}

        db_session.expire_all()
        db_record = (
            db_session.query(DietSurvey)
            .filter(DietSurvey.patient_id == sample_patient.id)
            .first()
        )
        assert db_record is not None
        assert db_record.water_intake_ml == 3200
        assert db_record.food_preference == "Vegetarian"
        assert db_record.allergies == ["peanuts", "shellfish"]

    def test_update_diet_survey_patient_id_mismatch(
        self, client, sample_patient, auth_headers, valid_survey_payload
    ):
        client.post(
            "/api/diet-surveys/", json=valid_survey_payload, headers=auth_headers
        )

        mismatched_payload = dict(valid_survey_payload)
        mismatched_payload["patient_id"] = str(uuid.uuid4())

        response = client.put(
            f"/api/diet-surveys/{sample_patient.id}",
            json=mismatched_payload,
            headers=auth_headers,
        )
        assert response.status_code == 422

    def test_update_diet_survey_updates_latest_only(
        self, client, db_session, sample_patient, auth_headers
    ):
        now = datetime.now(timezone.utc)
        older = DietSurvey(
            patient_id=sample_patient.id,
            food_preference="Keto",
            allergies=[],
            dietary_restrictions=[],
            meals_per_day=2,
            created_at=now - timedelta(days=1),
        )
        newer = DietSurvey(
            patient_id=sample_patient.id,
            food_preference="Mediterranean",
            allergies=["dairy"],
            dietary_restrictions=[],
            meals_per_day=4,
            created_at=now,
        )
        db_session.add_all([older, newer])
        db_session.commit()
        db_session.refresh(older)
        db_session.refresh(newer)

        put_res = client.put(
            f"/api/diet-surveys/{sample_patient.id}",
            json={"food_preference": "Pescatarian"},
            headers=auth_headers,
        )
        assert put_res.status_code == 200
        assert put_res.json()["id"] == str(newer.id)
        assert put_res.json()["food_preference"] == "Pescatarian"

        db_session.expire_all()
        reloaded_older = (
            db_session.query(DietSurvey).filter(DietSurvey.id == older.id).first()
        )
        reloaded_newer = (
            db_session.query(DietSurvey).filter(DietSurvey.id == newer.id).first()
        )
        assert reloaded_older.food_preference == "Keto"
        assert reloaded_newer.food_preference == "Pescatarian"
