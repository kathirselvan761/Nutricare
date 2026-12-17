import uuid

from app.dependencies import hash_password
from app.models import User


class TestAdminAuthentication:
    """Tests for /api/admin/* authentication, RBAC, and session revocation."""

    def _seed_admin(self, db_session, email="admin@nutricare.ai", password="AdminPassword123!"):
        admin = User(
            id=uuid.uuid4(),
            full_name="System Admin",
            email=email,
            password_hash=hash_password(password),
            role="admin",
            is_active=True,
        )
        db_session.add(admin)
        db_session.commit()
        db_session.refresh(admin)
        return admin

    def test_valid_admin_login_and_protected_endpoints(self, client, db_session):
        admin = self._seed_admin(db_session)

        login_res = client.post(
            "/api/admin/login",
            json={"email": "ADMIN@nutricare.ai", "password": "AdminPassword123!"},
        )
        assert login_res.status_code == 200
        body = login_res.json()
        assert body["admin_id"] == str(admin.id)
        assert body["token_type"] == "bearer"
        assert len(body["access_token"]) >= 32
        assert body["profile"]["role"] == "admin"
        assert body["profile"]["email"] == "admin@nutricare.ai"
        assert "password_hash" not in body["profile"]

        headers = {"Authorization": f"Bearer {body['access_token']}"}

        me_res = client.get("/api/admin/me", headers=headers)
        assert me_res.status_code == 200
        assert me_res.json()["id"] == str(admin.id)
        assert me_res.json()["role"] == "admin"

        overview_res = client.get("/api/admin/overview", headers=headers)
        assert overview_res.status_code == 200
        assert overview_res.json()["admin_id"] == str(admin.id)
        assert overview_res.json()["role"] == "admin"

        logout_res = client.post("/api/admin/logout", headers=headers)
        assert logout_res.status_code == 200

        # Revoked admin token must fail with 401
        assert client.get("/api/admin/me", headers=headers).status_code == 401
        assert client.get("/api/admin/overview", headers=headers).status_code == 401

    def test_admin_login_invalid_credentials_returns_401(self, client, db_session):
        self._seed_admin(db_session)

        wrong_pw = client.post(
            "/api/admin/login",
            json={"email": "admin@nutricare.ai", "password": "WrongPassword"},
        )
        assert wrong_pw.status_code == 401

        unknown = client.post(
            "/api/admin/login",
            json={"email": "unknown-admin@nutricare.ai", "password": "AdminPassword123!"},
        )
        assert unknown.status_code == 401

    def test_patient_cannot_login_as_admin_or_access_admin_routes(self, client):
        reg_res = client.post(
            "/api/auth/register",
            json={
                "full_name": "Regular Patient",
                "email": "patient@example.com",
                "password": "PatientPassword123!",
                "role": "admin",  # Attempted privilege escalation must be ignored
            },
        )
        assert reg_res.status_code == 200
        assert reg_res.json()["profile"]["role"] == "patient"
        patient_headers = {"Authorization": f"Bearer {reg_res.json()['access_token']}"}

        # Patient attempting /api/admin/login -> 403 Forbidden
        admin_login = client.post(
            "/api/admin/login",
            json={"email": "patient@example.com", "password": "PatientPassword123!"},
        )
        assert admin_login.status_code == 403

        # Patient token attempting protected admin routes -> 403 Forbidden
        assert client.get("/api/admin/me", headers=patient_headers).status_code == 403
        assert client.get("/api/admin/overview", headers=patient_headers).status_code == 403
        assert client.post("/api/admin/logout", headers=patient_headers).status_code == 403

    def test_unauthorized_admin_requests_return_401(self, client):
        assert client.get("/api/admin/me").status_code == 401
        assert client.get("/api/admin/overview").status_code == 401
        assert client.post("/api/admin/logout").status_code == 401

        bad_headers = {"Authorization": "Bearer invalid-admin-token"}
        assert client.get("/api/admin/me", headers=bad_headers).status_code == 401
        assert client.get("/api/admin/overview", headers=bad_headers).status_code == 401
