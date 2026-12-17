from app.dependencies import hash_password
from app.models import User


class TestThreeRoleAuthAndPatientAssignment:
    """End-to-end verification of Patient, Admin, Doctor auth, approval, and assignment."""

    def test_complete_three_role_assignment_reassignment_and_isolation(
        self, client, db_session
    ):
        # Seed Admin directly in DB (admin cannot self-register)
        admin = User(
            full_name="Portal Admin",
            email="v6_admin@nutricare.ai",
            password_hash=hash_password("AdminPass123!"),
            role="admin",
            is_active=True,
        )
        db_session.add(admin)
        db_session.commit()

        # 1. Patient registers and creates health/diet surveys & preferences
        p_reg = client.post(
            "/api/auth/register",
            json={
                "full_name": "V6 Patient",
                "email": "v6_patient@example.com",
                "password": "PatientPass123!",
                "phone_number": "+919876500001",
            },
        )
        assert p_reg.status_code in (200, 201)
        patient_id = p_reg.json()["patient_id"]
        patient_headers = {"Authorization": f"Bearer {p_reg.json()['access_token']}"}

        assert (
            client.post(
                "/api/health-surveys/",
                json={
                    "age": 29,
                    "gender": "Female",
                    "height_cm": 162.0,
                    "weight_kg": 58.0,
                    "diagnosed_conditions": ["None"],
                    "medications": [],
                    "activity_level": "Moderately Active",
                    "smoking_status": "Non-smoker",
                },
                headers=patient_headers,
            ).status_code
            in (200, 201)
        )
        assert (
            client.post(
                "/api/diet-surveys/",
                json={
                    "food_preference": "Vegetarian",
                    "allergies": ["Peanuts"],
                    "dietary_restrictions": ["Low-GI"],
                    "meals_per_day": 3,
                    "water_intake_ml": 2000,
                },
                headers=patient_headers,
            ).status_code
            in (200, 201)
        )
        assert (
            client.put(
                "/api/patients/me/preferences",
                json={"fitness_goal": "Maintain", "cuisine_preferences": ["north_indian"]},
                headers=patient_headers,
            ).status_code
            == 200
        )

        # Role isolation: Patient cannot access Admin or Doctor endpoints
        assert client.get("/api/admin/patients", headers=patient_headers).status_code == 403
        assert client.get("/api/doctors/patients", headers=patient_headers).status_code == 403

        # 2. Register Doctor 1 & Doctor 2 (both start pending; login blocked with 403)
        d1_reg = client.post(
            "/api/doctors/register",
            json={
                "full_name": "Dr. One",
                "email": "v6_doc1@example.com",
                "password": "DoctorPass123!",
                "qualification": "MBBS, MD",
                "specialization": "Clinical Nutrition",
                "license_number": "LIC-V6-001",
            },
        )
        assert d1_reg.status_code in (200, 201)
        doc1_id = d1_reg.json()["doctor_id"]
        assert d1_reg.json()["verification_status"] == "pending"

        d2_reg = client.post(
            "/api/doctors/register",
            json={
                "full_name": "Dr. Two",
                "email": "v6_doc2@example.com",
                "password": "DoctorPass123!",
                "qualification": "MBBS",
                "specialization": "Dietetics",
                "license_number": "LIC-V6-002",
            },
        )
        assert d2_reg.status_code in (200, 201)
        doc2_id = d2_reg.json()["doctor_id"]

        assert (
            client.post(
                "/api/doctors/login",
                json={"email": "v6_doc1@example.com", "password": "DoctorPass123!"},
            ).status_code
            == 403
        )

        # 3. Admin logs in, views pending doctors & registered patients
        a_login = client.post(
            "/api/admin/login",
            json={"email": "v6_admin@nutricare.ai", "password": "AdminPass123!"},
        )
        assert a_login.status_code == 200
        admin_headers = {"Authorization": f"Bearer {a_login.json()['access_token']}"}

        pending_res = client.get("/api/admin/doctors/pending", headers=admin_headers)
        assert pending_res.status_code == 200
        assert len(pending_res.json()) == 2

        # Cannot assign pending Doctor 2 -> 422
        assert (
            client.post(
                f"/api/admin/patients/{patient_id}/assign-doctor",
                json={"doctor_id": doc2_id},
                headers=admin_headers,
            ).status_code
            == 422
        )

        # Approve Doctor 1
        assert (
            client.post(f"/api/admin/doctors/{doc1_id}/approve", headers=admin_headers).status_code
            == 200
        )

        # Admin views registered patients & patient details, then assigns Doctor 1
        pts_res = client.get("/api/admin/patients", headers=admin_headers)
        assert pts_res.status_code == 200
        assert any(p["patient_id"] == patient_id and p["assigned_doctor_id"] is None for p in pts_res.json())

        assign1 = client.post(
            f"/api/admin/patients/{patient_id}/assign-doctor",
            json={"doctor_id": doc1_id},
            headers=admin_headers,
        )
        assert assign1.status_code == 200
        assert assign1.json()["patient"]["assigned_doctor_id"] == doc1_id
        assert assign1.json()["patient"]["health_survey_completed"] is True
        assert assign1.json()["patient"]["diet_survey_completed"] is True

        # 4. Doctor 1 logs in and reads assigned patient profile, health/diet surveys, and preferences
        d1_login = client.post(
            "/api/doctors/login",
            json={"email": "v6_doc1@example.com", "password": "DoctorPass123!"},
        )
        assert d1_login.status_code == 200
        doc1_headers = {"Authorization": f"Bearer {d1_login.json()['access_token']}"}

        assert len(client.get("/api/doctors/patients", headers=doc1_headers).json()) == 1
        assert client.get(f"/api/doctors/patients/{patient_id}", headers=doc1_headers).status_code == 200
        assert (
            client.get(f"/api/doctors/patients/{patient_id}/health-survey", headers=doc1_headers).status_code
            == 200
        )
        assert (
            client.get(f"/api/doctors/patients/{patient_id}/diet-survey", headers=doc1_headers).status_code
            == 200
        )
        assert (
            client.get(f"/api/doctors/patients/{patient_id}/preferences", headers=doc1_headers).status_code
            == 200
        )

        # Doctor cannot modify patient's survey -> 403
        assert (
            client.post(
                "/api/health-surveys/",
                json={"age": 30, "gender": "Female", "height_cm": 162.0, "weight_kg": 58.0},
                headers=doc1_headers,
            ).status_code
            == 403
        )

        # 5. Admin approves Doctor 2 and reassigns patient from Doctor 1 -> Doctor 2
        assert (
            client.post(f"/api/admin/doctors/{doc2_id}/approve", headers=admin_headers).status_code
            == 200
        )
        reassign = client.post(
            f"/api/admin/patients/{patient_id}/assign-doctor",
            json={"doctor_id": doc2_id},
            headers=admin_headers,
        )
        assert reassign.status_code == 200
        assert reassign.json()["patient"]["assigned_doctor_id"] == doc2_id

        # Doctor 1 now loses access (403) and Doctor 2 gains access (200)
        assert client.get(f"/api/doctors/patients/{patient_id}", headers=doc1_headers).status_code == 403
        assert client.get("/api/doctors/patients", headers=doc1_headers).json() == []

        d2_login = client.post(
            "/api/doctors/login",
            json={"email": "v6_doc2@example.com", "password": "DoctorPass123!"},
        )
        assert d2_login.status_code == 200
        doc2_headers = {"Authorization": f"Bearer {d2_login.json()['access_token']}"}
        assert len(client.get("/api/doctors/patients", headers=doc2_headers).json()) == 1
        assert client.get(f"/api/doctors/patients/{patient_id}", headers=doc2_headers).status_code == 200

        # 6. Logout revokes session
        assert client.post("/api/doctors/logout", headers=doc2_headers).status_code == 200
        assert client.get("/api/doctors/patients", headers=doc2_headers).status_code == 401
