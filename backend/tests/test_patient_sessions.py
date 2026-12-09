import hashlib
import uuid
from datetime import datetime, timedelta, timezone

from app.models import DietSurvey, PatientSession, User


class TestAnonymousPatientSessions:
    """Tests for anonymous patient creation, token hashing, verification, and revocation."""

    def test_create_anonymous_patient_and_token_hash_storage(self, client, db_session):
        res = client.post("/api/patients/anonymous")
        assert res.status_code == 200
        body = res.json()

        patient_id = uuid.UUID(body["patient_id"])
        raw_token = body["access_token"]
        assert body["token_type"] == "bearer"
        assert len(raw_token) >= 32

        # Verify User record created without email/password
        patient = db_session.query(User).filter(User.id == patient_id).first()
        assert patient is not None
        assert patient.role == "patient"
        assert patient.is_active is True
        assert patient.email is None
        assert patient.password_hash is None

        # Verify only SHA-256 hash is stored in patient_sessions
        expected_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        session = (
            db_session.query(PatientSession)
            .filter(PatientSession.patient_id == patient_id)
            .first()
        )
        assert session is not None
        assert session.token_hash == expected_hash
        assert session.token_hash != raw_token
        assert session.revoked_at is None

    def test_valid_token_allows_survey_access(self, client, anonymous_session):
        headers = anonymous_session["headers"]
        patient_id = str(anonymous_session["patient_id"])

        post_res = client.post(
            "/api/diet-surveys/",
            json={"food_preference": "Vegan", "meals_per_day": 3},
            headers=headers,
        )
        assert post_res.status_code == 200
        assert post_res.json()["patient_id"] == patient_id

        get_res = client.get(f"/api/diet-surveys/{patient_id}", headers=headers)
        assert get_res.status_code == 200
        assert get_res.json()["food_preference"] == "Vegan"

    def test_missing_token_returns_401(self, client, sample_patient):
        assert client.post("/api/diet-surveys/", json={}).status_code == 401
        assert client.get(f"/api/diet-surveys/{sample_patient.id}").status_code == 401
        assert (
            client.put(f"/api/diet-surveys/{sample_patient.id}", json={}).status_code
            == 401
        )
        assert client.post("/api/patients/session/revoke").status_code == 401

    def test_invalid_token_returns_401(self, client, sample_patient):
        bad_headers = {"Authorization": "Bearer completely-invalid-token"}
        assert (
            client.post("/api/diet-surveys/", json={}, headers=bad_headers).status_code
            == 401
        )
        assert (
            client.get(
                f"/api/diet-surveys/{sample_patient.id}", headers=bad_headers
            ).status_code
            == 401
        )

    def test_expired_token_returns_401(self, client, db_session, anonymous_session):
        session = (
            db_session.query(PatientSession)
            .filter(PatientSession.patient_id == anonymous_session["patient_id"])
            .first()
        )
        session.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db_session.commit()

        res = client.get(
            f"/api/diet-surveys/{anonymous_session['patient_id']}",
            headers=anonymous_session["headers"],
        )
        assert res.status_code == 401

    def test_revoke_session_and_subsequent_401(
        self, client, db_session, anonymous_session
    ):
        headers = anonymous_session["headers"]
        revoke_res = client.post("/api/patients/session/revoke", headers=headers)
        assert revoke_res.status_code == 200
        assert revoke_res.json()["message"] == "Session revoked successfully"

        db_session.expire_all()
        session = (
            db_session.query(PatientSession)
            .filter(PatientSession.patient_id == anonymous_session["patient_id"])
            .first()
        )
        assert session.revoked_at is not None

        # Subsequent use of revoked token must return 401
        res = client.post(
            "/api/diet-surveys/",
            json={"food_preference": "Keto"},
            headers=headers,
        )
        assert res.status_code == 401

    def test_patient_a_cannot_access_or_modify_patient_b_survey(self, client):
        patient_a = client.post("/api/patients/anonymous").json()
        patient_b = client.post("/api/patients/anonymous").json()

        headers_a = {"Authorization": f"Bearer {patient_a['access_token']}"}
        headers_b = {"Authorization": f"Bearer {patient_b['access_token']}"}

        # Patient B creates a survey
        create_b = client.post(
            "/api/diet-surveys/",
            json={"food_preference": "Mediterranean", "meals_per_day": 3},
            headers=headers_b,
        )
        assert create_b.status_code == 200

        # Patient A cannot GET or PUT Patient B's survey
        assert (
            client.get(
                f"/api/diet-surveys/{patient_b['patient_id']}", headers=headers_a
            ).status_code
            == 403
        )
        assert (
            client.put(
                f"/api/diet-surveys/{patient_b['patient_id']}",
                json={"food_preference": "Vegan"},
                headers=headers_a,
            ).status_code
            == 403
        )

        # Patient A spoofing patient_b's ID in POST body still saves under Patient A
        spoof_post = client.post(
            "/api/diet-surveys/",
            json={
                "patient_id": patient_b["patient_id"],
                "food_preference": "Keto",
            },
            headers=headers_a,
        )
        assert spoof_post.status_code == 200
        assert spoof_post.json()["patient_id"] == patient_a["patient_id"]

    def test_existing_records_remain_intact(self, client, db_session):
        existing_doctor = User(
            id=uuid.uuid4(),
            full_name="Dr. Existing",
            email="doctor-existing@example.com",
            password_hash="hashed_pw",
            role="doctor",
            is_active=True,
        )
        db_session.add(existing_doctor)
        db_session.commit()

        # Creating anonymous patients does not alter or delete existing users
        res = client.post("/api/patients/anonymous")
        assert res.status_code == 200

        reloaded_doctor = (
            db_session.query(User).filter(User.id == existing_doctor.id).first()
        )
        assert reloaded_doctor is not None
        assert reloaded_doctor.email == "doctor-existing@example.com"
        assert reloaded_doctor.role == "doctor"

    def test_get_and_update_patient_profile(self, client, anonymous_session):
        headers = anonymous_session["headers"]
        patient_id = str(anonymous_session["patient_id"])

        # Initially no surveys completed and null name/phone
        me_res = client.get("/api/patients/me", headers=headers)
        assert me_res.status_code == 200
        me_data = me_res.json()
        assert me_data["id"] == patient_id
        assert me_data["role"] == "patient"
        assert me_data["full_name"] is None
        assert me_data["phone_number"] is None
        assert me_data["health_survey_completed"] is False
        assert me_data["diet_survey_completed"] is False

        # Update full_name and phone_number
        put_res = client.put(
            "/api/patients/me",
            json={"full_name": "Aarav Sharma", "phone_number": "+919876543210"},
            headers=headers,
        )
        assert put_res.status_code == 200
        assert put_res.json()["full_name"] == "Aarav Sharma"
        assert put_res.json()["phone_number"] == "+919876543210"

        # Partial update preserves full_name
        partial_res = client.put(
            "/api/patients/me",
            json={"phone_number": "+911122334455"},
            headers=headers,
        )
        assert partial_res.status_code == 200
        assert partial_res.json()["full_name"] == "Aarav Sharma"
        assert partial_res.json()["phone_number"] == "+911122334455"

        # Submit diet & health surveys -> completion flags become True
        assert (
            client.post(
                "/api/diet-surveys/",
                json={"food_preference": "Vegetarian"},
                headers=headers,
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/api/health-surveys/",
                json={"age": 30, "gender": "Male", "height_cm": 175.0, "weight_kg": 72.0},
                headers=headers,
            ).status_code
            == 200
        )

        refreshed = client.get("/api/patients/me", headers=headers)
        assert refreshed.status_code == 200
        assert refreshed.json()["health_survey_completed"] is True
        assert refreshed.json()["diet_survey_completed"] is True

    def test_profile_endpoints_require_auth(self, client):
        assert client.get("/api/patients/me").status_code == 401
        assert (
            client.put("/api/patients/me", json={"full_name": "Unauthorized"}).status_code
            == 401
        )
