import uuid

from app.models import PatientSession, User


class TestEmailPasswordAuthentication:
    """Tests for /api/auth/register, /api/auth/login, and existing patient data retrieval."""

    def test_register_success_hashes_password_and_returns_session(self, client, db_session):
        payload = {
            "full_name": "Meera Krishnan",
            "email": "Meera.Krishnan@Example.com",
            "password": "StrongPassword123",
            "phone_number": "+919876543210",
        }
        res = client.post("/api/auth/register", json=payload)
        assert res.status_code == 200
        body = res.json()

        patient_id = uuid.UUID(body["patient_id"])
        assert body["token_type"] == "bearer"
        assert len(body["access_token"]) >= 32
        assert body["profile"]["id"] == str(patient_id)
        assert body["profile"]["full_name"] == "Meera Krishnan"
        assert body["profile"]["email"] == "meera.krishnan@example.com"
        assert body["profile"]["phone_number"] == "+919876543210"
        assert "password_hash" not in body
        assert "password_hash" not in body["profile"]

        # Verify bcrypt hash in DB (never plaintext)
        user = db_session.query(User).filter(User.id == patient_id).first()
        assert user is not None
        assert user.password_hash != "StrongPassword123"
        assert user.password_hash.startswith("$2")

        # Verify session token hash stored
        session = (
            db_session.query(PatientSession)
            .filter(PatientSession.patient_id == patient_id)
            .first()
        )
        assert session is not None
        assert session.token_hash != body["access_token"]

    def test_register_duplicate_email_rejected(self, client):
        payload = {
            "full_name": "Patient One",
            "email": "duplicate@example.com",
            "password": "StrongPassword123",
        }
        assert client.post("/api/auth/register", json=payload).status_code == 200

        # Case-insensitive duplicate
        dup = dict(payload, full_name="Patient Two", email="DUPLICATE@example.com")
        res = client.post("/api/auth/register", json=dup)
        assert res.status_code == 409

    def test_login_success_preserves_patient_id_and_retrieves_existing_surveys(self, client):
        # 1. Register patient
        reg_res = client.post(
            "/api/auth/register",
            json={
                "full_name": "Arjun Verma",
                "email": "arjun@example.com",
                "password": "Password1234",
            },
        )
        assert reg_res.status_code == 200
        original_patient_id = reg_res.json()["patient_id"]
        reg_headers = {"Authorization": f"Bearer {reg_res.json()['access_token']}"}

        # 2. Save Health & Dietary surveys
        assert (
            client.post(
                "/api/health-surveys/",
                json={"age": 35, "gender": "Male", "height_cm": 176.0, "weight_kg": 74.0},
                headers=reg_headers,
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/api/diet-surveys/",
                json={"food_preference": "Vegetarian", "meals_per_day": 3},
                headers=reg_headers,
            ).status_code
            == 200
        )

        # 3. Revoke initial session (logout)
        assert (
            client.post("/api/patients/session/revoke", headers=reg_headers).status_code
            == 200
        )
        assert client.get("/api/patients/me", headers=reg_headers).status_code == 401

        # 4. Log back in -> must return the SAME patient_id and a new working token
        login_res = client.post(
            "/api/auth/login",
            json={"email": "ARJUN@example.com", "password": "Password1234"},
        )
        assert login_res.status_code == 200
        login_body = login_res.json()
        assert login_body["patient_id"] == original_patient_id
        assert "password_hash" not in login_body["profile"]

        login_headers = {"Authorization": f"Bearer {login_body['access_token']}"}

        # 5. Retrieve existing profile, Health Survey, and Dietary Survey
        me_res = client.get("/api/patients/me", headers=login_headers)
        assert me_res.status_code == 200
        assert me_res.json()["id"] == original_patient_id
        assert me_res.json()["health_survey_completed"] is True
        assert me_res.json()["diet_survey_completed"] is True

        hs_res = client.get(
            f"/api/health-surveys/{original_patient_id}", headers=login_headers
        )
        assert hs_res.status_code == 200
        assert hs_res.json()["age"] == 35

        ds_res = client.get(
            f"/api/diet-surveys/{original_patient_id}", headers=login_headers
        )
        assert ds_res.status_code == 200
        assert ds_res.json()["food_preference"] == "Vegetarian"

    def test_login_invalid_password_returns_401(self, client):
        client.post(
            "/api/auth/register",
            json={
                "full_name": "Kavya Nair",
                "email": "kavya@example.com",
                "password": "CorrectPassword123",
            },
        )
        res = client.post(
            "/api/auth/login",
            json={"email": "kavya@example.com", "password": "WrongPassword"},
        )
        assert res.status_code == 401

    def test_login_unknown_email_returns_401(self, client):
        res = client.post(
            "/api/auth/login",
            json={"email": "nobody@example.com", "password": "SomePassword123"},
        )
        assert res.status_code == 401

    def test_link_anonymous_preserves_existing_surveys(self, client, anonymous_session):
        anon_id = str(anonymous_session["patient_id"])
        anon_headers = anonymous_session["headers"]

        assert (
            client.post(
                "/api/diet-surveys/",
                json={"food_preference": "Vegan", "meals_per_day": 4},
                headers=anon_headers,
            ).status_code
            == 200
        )

        link_res = client.post(
            "/api/auth/link-anonymous",
            json={
                "full_name": "Linked Patient",
                "email": "linked@example.com",
                "password": "LinkedPassword123",
            },
            headers=anon_headers,
        )
        assert link_res.status_code == 200
        assert link_res.json()["patient_id"] == anon_id
        assert link_res.json()["profile"]["diet_survey_completed"] is True
