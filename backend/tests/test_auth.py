import uuid

from app.models import PatientSession, User
from app.routers import auth as auth_router


class TestEmailPasswordAuthentication:
    """Tests for /api/auth/register, /api/auth/login, and existing patient data retrieval."""

    def test_register_success_hashes_password_and_returns_session(self, client, db_session):
        payload = {
            "full_name": "Meera Krishnan",
            "email": "Meera.Krishnan@Example.com",
            "password": "Strong12!",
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
        assert user.password_hash != "Strong12!"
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
            "password": "Strong12!",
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
                "password": "Pass1234!",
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
            json={"email": "ARJUN@example.com", "password": "Pass1234!"},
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
                "password": "Correct12!",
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
                "password": "Linked12!",
            },
            headers=anon_headers,
        )
        assert link_res.status_code == 200
        assert link_res.json()["patient_id"] == anon_id
        assert link_res.json()["profile"]["diet_survey_completed"] is True

    def test_registration_validation_rejects_invalid_and_creates_no_user(self, client, db_session):
        invalid_cases = [
            {"full_name": "Valid User", "email": "valid@gmail.com", "password": "abc"},
            {"full_name": "Valid User", "email": "valid@gmail.com", "password": "Abc123!"},
            {"full_name": "Valid User", "email": "12345@gmail.com", "password": "Abcdef12!"},
            {"full_name": "Valid User", "email": "invalid-email", "password": "Abcdef12!"},
            {"full_name": "Valid User", "email": "valid@gmail.com", "password": "NoSpecial12"},
        ]
        for payload in invalid_cases:
            res = client.post("/api/auth/register", json=payload)
            assert res.status_code == 422

        assert db_session.query(User).filter(User.email.isnot(None)).count() == 0

        # Valid uppercase email normalizes to lowercase and persists
        ok = client.post(
            "/api/auth/register",
            json={
                "full_name": "Mahi User",
                "email": "MAHI@GMAIL.COM",
                "password": "Abcdef12!",
            },
        )
        assert ok.status_code == 200
        assert ok.json()["profile"]["email"] == "mahi@gmail.com"
        assert db_session.query(User).filter(User.email == "mahi@gmail.com").count() == 1

    def test_registration_rolls_back_user_if_session_creation_fails(
        self, client, db_session, monkeypatch
    ):
        def _boom(user, db):
            raise RuntimeError("Simulated session error")

        monkeypatch.setattr(auth_router, "_issue_session_for_user", _boom)

        res = client.post(
            "/api/auth/register",
            json={
                "full_name": "Rollback Test",
                "email": "rollback@gmail.com",
                "password": "Abcdef12!",
            },
        )
        assert res.status_code == 500
        assert db_session.query(User).filter(User.email == "rollback@gmail.com").count() == 0
