import uuid

from app.dependencies import hash_password
from app.models import Doctor, User


class TestDoctorRegistrationAndAdminApproval:
    """Tests for doctor registration, RBAC, and admin approval workflow."""

    def _create_admin_headers(self, client, db_session, email="admin-doc@nutricare.ai"):
        admin = User(
            id=uuid.uuid4(),
            full_name="Lead Admin",
            email=email,
            password_hash=hash_password("AdminSecret123!"),
            role="admin",
            is_active=True,
        )
        db_session.add(admin)
        db_session.commit()

        login_res = client.post(
            "/api/admin/login",
            json={"email": email, "password": "AdminSecret123!"},
        )
        assert login_res.status_code == 200
        return {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    def _register_sample_doctor(self, client, email="dr.asha@nutricare.ai", license_no="MED-2026-001"):
        return client.post(
            "/api/doctors/register",
            json={
                "full_name": "Dr. Asha Menon",
                "email": email,
                "password": "DoctorPassword123!",
                "phone_number": "+919876543210",
                "qualification": "MBBS, MD (Nutrition)",
                "specialization": "Clinical Dietetics",
                "license_number": license_no,
            },
        )

    def test_doctor_registration_succeeds_with_pending_status(self, client, db_session):
        res = self._register_sample_doctor(client)
        assert res.status_code == 200
        body = res.json()

        doctor_id = uuid.UUID(body["doctor_id"])
        user_id = uuid.UUID(body["user_id"])
        assert body["verification_status"] == "pending"
        assert body["token_type"] == "bearer"
        assert len(body["access_token"]) >= 32
        assert body["doctor"]["qualification"] == "MBBS, MD (Nutrition)"
        assert body["doctor"]["specialization"] == "Clinical Dietetics"
        assert body["doctor"]["license_number"] == "MED-2026-001"
        assert "password_hash" not in body["doctor"]

        user_row = db_session.query(User).filter(User.id == user_id).first()
        assert user_row is not None
        assert user_row.role == "doctor"
        assert user_row.password_hash != "DoctorPassword123!"

        doc_row = db_session.query(Doctor).filter(Doctor.id == doctor_id).first()
        assert doc_row is not None
        assert doc_row.verification_status == "pending"

        # Duplicate email or license -> 409
        assert self._register_sample_doctor(client, license_no="MED-2026-999").status_code == 409
        assert (
            self._register_sample_doctor(client, email="dr.other@nutricare.ai").status_code
            == 409
        )

    def test_pending_doctor_cannot_access_protected_doctor_api_or_approve_self(self, client):
        reg_res = self._register_sample_doctor(client)
        assert reg_res.status_code == 200
        doctor_id = reg_res.json()["doctor_id"]
        doc_headers = {"Authorization": f"Bearer {reg_res.json()['access_token']}"}

        # Pending doctor blocked from protected Doctor Portal API
        assert client.get("/api/doctors/me", headers=doc_headers).status_code == 403

        # Doctor cannot self-approve
        assert (
            client.post(
                f"/api/admin/doctors/{doctor_id}/approve", headers=doc_headers
            ).status_code
            == 403
        )

    def test_admin_views_pending_details_approves_and_persists(self, client, db_session):
        admin_headers = self._create_admin_headers(client, db_session)

        reg_res = self._register_sample_doctor(client)
        assert reg_res.status_code == 200
        doctor_id = reg_res.json()["doctor_id"]
        doc_headers = {"Authorization": f"Bearer {reg_res.json()['access_token']}"}

        # Admin views pending list
        pending_res = client.get("/api/admin/doctors/pending", headers=admin_headers)
        assert pending_res.status_code == 200
        pending_ids = [d["doctor_id"] for d in pending_res.json()]
        assert doctor_id in pending_ids

        # Admin views doctor details
        detail_res = client.get(f"/api/admin/doctors/{doctor_id}", headers=admin_headers)
        assert detail_res.status_code == 200
        assert detail_res.json()["verification_status"] == "pending"
        assert detail_res.json()["full_name"] == "Dr. Asha Menon"

        # Admin approves doctor
        approve_res = client.post(
            f"/api/admin/doctors/{doctor_id}/approve", headers=admin_headers
        )
        assert approve_res.status_code == 200
        assert approve_res.json()["message"] == "Doctor approved successfully"
        assert approve_res.json()["doctor"]["verification_status"] == "approved"

        # Verify persisted in DB & approved list & removed from pending list
        db_session.expire_all()
        doc_row = db_session.query(Doctor).filter(Doctor.id == uuid.UUID(doctor_id)).first()
        assert doc_row.verification_status == "approved"

        pending_after = client.get("/api/admin/doctors/pending", headers=admin_headers).json()
        assert all(d["doctor_id"] != doctor_id for d in pending_after)

        approved_after = client.get("/api/admin/doctors/approved", headers=admin_headers).json()
        assert any(d["doctor_id"] == doctor_id for d in approved_after)

        # Approved doctor can now access protected Doctor Portal API
        me_res = client.get("/api/doctors/me", headers=doc_headers)
        assert me_res.status_code == 200
        assert me_res.json()["verification_status"] == "approved"

    def test_patient_cannot_access_admin_doctor_routes(self, client, db_session):
        reg_res = client.post(
            "/api/auth/register",
            json={
                "full_name": "Patient User",
                "email": "pat-doc-test@example.com",
                "password": "Password123!",
            },
        )
        assert reg_res.status_code == 200
        pat_headers = {"Authorization": f"Bearer {reg_res.json()['access_token']}"}

        doc_res = self._register_sample_doctor(client)
        doctor_id = doc_res.json()["doctor_id"]

        assert client.get("/api/admin/doctors/pending", headers=pat_headers).status_code == 403
        assert client.get("/api/admin/doctors/approved", headers=pat_headers).status_code == 403
        assert client.get(f"/api/admin/doctors/{doctor_id}", headers=pat_headers).status_code == 403
        assert client.post(f"/api/admin/doctors/{doctor_id}/approve", headers=pat_headers).status_code == 403
        assert client.get("/api/doctors/me", headers=pat_headers).status_code == 403

    def test_unauthorized_requests_return_401(self, client):
        fake_id = uuid.uuid4()
        assert client.get("/api/admin/doctors/pending").status_code == 401
        assert client.get("/api/admin/doctors/approved").status_code == 401
        assert client.get(f"/api/admin/doctors/{fake_id}").status_code == 401
        assert client.post(f"/api/admin/doctors/{fake_id}/approve").status_code == 401
        assert client.post(f"/api/admin/doctors/{fake_id}/reject").status_code == 401
        assert client.get("/api/doctors/me").status_code == 401

    def test_admin_reject_doctor_blocks_login_and_duplicate_transitions_return_409(
        self, client, db_session
    ):
        admin_email = "admin-reject@nutricare.ai"
        admin_pw = "AdminSecret123!"
        admin = User(
            id=uuid.uuid4(),
            full_name="Reject Admin",
            email=admin_email,
            password_hash=hash_password(admin_pw),
            role="admin",
            is_active=True,
        )
        db_session.add(admin)
        db_session.commit()

        reg_res = client.post(
            "/api/doctors/register",
            json={
                "full_name": "Dr. Kavya Nair",
                "email": "dr.kavya@clinic.org",
                "password": "DoctorPassword123!",
                "qualification": "MBBS, DNB",
                "specialization": "Internal Medicine",
                "license_number": "MED-REJ-2026",
            },
        )
        assert reg_res.status_code == 200
        doctor_id = reg_res.json()["doctor_id"]
        prior_doctor_token = reg_res.json()["access_token"]
        doc_headers = {"Authorization": f"Bearer {prior_doctor_token}"}

        admin_login = client.post(
            "/api/admin/login",
            json={"email": admin_email, "password": admin_pw},
        )
        assert admin_login.status_code == 200
        admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

        # Reject pending doctor
        reject_res = client.post(
            f"/api/admin/doctors/{doctor_id}/reject",
            headers=admin_headers,
        )
        assert reject_res.status_code == 200
        assert reject_res.json()["doctor"]["verification_status"] == "rejected"

        # Persisted in database and removed from pending & approved lists
        db_session.expire_all()
        doc_row = db_session.query(Doctor).filter(Doctor.id == uuid.UUID(doctor_id)).first()
        assert doc_row is not None
        assert doc_row.verification_status == "rejected"

        pending_ids = [d["doctor_id"] for d in client.get("/api/admin/doctors/pending", headers=admin_headers).json()]
        approved_ids = [d["doctor_id"] for d in client.get("/api/admin/doctors/approved", headers=admin_headers).json()]
        assert doctor_id not in pending_ids
        assert doctor_id not in approved_ids

        # Duplicate reject -> 409, approving an already rejected doctor -> 409
        dup_reject = client.post(f"/api/admin/doctors/{doctor_id}/reject", headers=admin_headers)
        assert dup_reject.status_code == 409
        assert "rejected" in dup_reject.json()["detail"].lower()

        approve_rejected = client.post(f"/api/admin/doctors/{doctor_id}/approve", headers=admin_headers)
        assert approve_rejected.status_code == 409

        # Rejected doctor login must fail with 403 and distinct rejected message (not pending)
        rej_login = client.post(
            "/api/doctors/login",
            json={"email": "dr.kavya@clinic.org", "password": "DoctorPassword123!"},
        )
        assert rej_login.status_code == 403
        assert "rejected" in rej_login.json()["detail"].lower()

        # Previously issued token must no longer grant /api/doctors/me access (revoked -> 401 or rejected -> 403)
        me_after_reject = client.get("/api/doctors/me", headers=doc_headers)
        assert me_after_reject.status_code in (401, 403)

    def test_duplicate_approve_returns_409_and_patient_cannot_reject_403(self, client, db_session):
        admin = User(
            id=uuid.uuid4(),
            full_name="Approval Admin",
            email="admin-dup@nutricare.ai",
            password_hash=hash_password("AdminSecret123!"),
            role="admin",
            is_active=True,
        )
        db_session.add(admin)
        db_session.commit()

        reg_res = client.post(
            "/api/doctors/register",
            json={
                "full_name": "Dr.Arjun Rao",
                "email": "dr.arjun@clinic.org",
                "password": "DoctorPassword123!",
                "qualification": "MBBS, MD",
                "specialization": "Dietetics",
                "license_number": "MED-DUP-2026",
            },
        )
        doctor_id = reg_res.json()["doctor_id"]

        patient_reg = client.post(
            "/api/auth/register",
            json={
                "full_name": "Normal Patient",
                "email": "normal.pat@example.com",
                "password": "PatientPassword123!",
            },
        )
        patient_headers = {"Authorization": f"Bearer {patient_reg.json()['access_token']}"}
        assert client.post(f"/api/admin/doctors/{doctor_id}/reject", headers=patient_headers).status_code == 403

        admin_login = client.post(
            "/api/admin/login",
            json={"email": "admin-dup@nutricare.ai", "password": "AdminSecret123!"},
        )
        admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

        first_approve = client.post(f"/api/admin/doctors/{doctor_id}/approve", headers=admin_headers)
        assert first_approve.status_code == 200
        assert first_approve.json()["doctor"]["verification_status"] == "approved"

        dup_approve = client.post(f"/api/admin/doctors/{doctor_id}/approve", headers=admin_headers)
        assert dup_approve.status_code == 409
        assert "approved" in dup_approve.json()["detail"].lower()

        reject_after_approve = client.post(f"/api/admin/doctors/{doctor_id}/reject", headers=admin_headers)
        assert reject_after_approve.status_code == 409
