import uuid

from app.dependencies import hash_password
from app.models import (
    DietSurvey,
    Doctor,
    DoctorPatientAssignment,
    HealthSurvey,
    User,
)


class TestDoctorPortalPatientManagement:
    """Tests for approved doctor login and read-only assigned patient management."""

    def _seed_doctor(self, db_session, email, status="approved", license_no="LIC-100"):
        user = User(
            id=uuid.uuid4(),
            full_name="Dr. Vikram Rao",
            email=email,
            password_hash=hash_password("DoctorPass123!"),
            role="doctor",
            is_active=True,
        )
        db_session.add(user)
        db_session.flush()
        doctor = Doctor(
            id=uuid.uuid4(),
            user_id=user.id,
            qualification="MBBS, MD",
            specialization="Nutrition",
            license_number=license_no,
            verification_status=status,
        )
        db_session.add(doctor)
        db_session.commit()
        return user, doctor

    def _seed_patient_with_surveys(self, db_session, email, name="Assigned Patient"):
        patient = User(
            id=uuid.uuid4(),
            full_name=name,
            email=email,
            password_hash=hash_password("PatientPass123!"),
            role="patient",
            is_active=True,
        )
        db_session.add(patient)
        db_session.flush()

        hs = HealthSurvey(
            patient_id=patient.id,
            age=38,
            gender="Female",
            height_cm=164.0,
            weight_kg=62.0,
            diagnosed_conditions=["Diabetes"],
            medications=["Metformin 500mg"],
            activity_level="Moderately Active",
            smoking_status="Non-smoker",
        )
        ds = DietSurvey(
            patient_id=patient.id,
            food_preference="Vegetarian",
            allergies=["Peanuts"],
            dietary_restrictions=["Low-sugar"],
            meals_per_day=3,
            water_intake_ml=2200,
        )
        db_session.add_all([hs, ds])
        db_session.commit()
        return patient

    def test_approved_doctor_login_succeeds_and_creates_no_patient(self, client, db_session):
        user, doctor = self._seed_doctor(db_session, "dr.approved@nutricare.ai", status="approved")
        users_before = db_session.query(User).count()

        res = client.post(
            "/api/doctors/login",
            json={"email": "DR.APPROVED@nutricare.ai", "password": "DoctorPass123!"},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["doctor_id"] == str(doctor.id)
        assert body["user_id"] == str(user.id)
        assert body["verification_status"] == "approved"
        assert body["token_type"] == "bearer"
        assert "password_hash" not in body["doctor"]
        assert db_session.query(User).count() == users_before

    def test_pending_doctor_login_rejected_with_403(self, client, db_session):
        self._seed_doctor(db_session, "dr.pending@nutricare.ai", status="pending", license_no="LIC-PEND")

        res = client.post(
            "/api/doctors/login",
            json={"email": "dr.pending@nutricare.ai", "password": "DoctorPass123!"},
        )
        assert res.status_code == 403

    def test_doctor_login_invalid_credentials_and_patient_role(self, client, db_session):
        self._seed_doctor(db_session, "dr.valid@nutricare.ai", status="approved", license_no="LIC-VAL")
        self._seed_patient_with_surveys(db_session, "pat.login@example.com")

        assert (
            client.post(
                "/api/doctors/login",
                json={"email": "dr.valid@nutricare.ai", "password": "WrongPassword"},
            ).status_code
            == 401
        )
        assert (
            client.post(
                "/api/doctors/login",
                json={"email": "unknown@nutricare.ai", "password": "DoctorPass123!"},
            ).status_code
            == 401
        )
        # Patient attempting doctor login -> 403
        assert (
            client.post(
                "/api/doctors/login",
                json={"email": "pat.login@example.com", "password": "PatientPass123!"},
            ).status_code
            == 403
        )

    def test_assigned_vs_unassigned_patient_and_survey_access(self, client, db_session):
        _, doctor = self._seed_doctor(db_session, "dr.portal@nutricare.ai", status="approved", license_no="LIC-PORT")
        assigned_patient = self._seed_patient_with_surveys(db_session, "assigned@example.com", "Assigned Patient")
        unassigned_patient = self._seed_patient_with_surveys(db_session, "unassigned@example.com", "Unassigned Patient")

        db_session.add(
            DoctorPatientAssignment(
                doctor_id=doctor.id,
                patient_id=assigned_patient.id,
                status="active",
            )
        )
        db_session.commit()

        login_res = client.post(
            "/api/doctors/login",
            json={"email": "dr.portal@nutricare.ai", "password": "DoctorPass123!"},
        )
        headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

        # List assigned patients -> contains only assigned_patient
        list_res = client.get("/api/doctors/patients", headers=headers)
        assert list_res.status_code == 200
        patients = list_res.json()
        assert len(patients) == 1
        assert patients[0]["patient_id"] == str(assigned_patient.id)
        assert patients[0]["health_survey_completed"] is True
        assert patients[0]["diet_survey_completed"] is True

        # Assigned patient detail + surveys -> 200
        detail_res = client.get(f"/api/doctors/patients/{assigned_patient.id}", headers=headers)
        assert detail_res.status_code == 200
        assert detail_res.json()["patient"]["full_name"] == "Assigned Patient"
        assert detail_res.json()["health_survey"]["age"] == 38
        assert detail_res.json()["diet_survey"]["food_preference"] == "Vegetarian"

        hs_res = client.get(f"/api/doctors/patients/{assigned_patient.id}/health-survey", headers=headers)
        assert hs_res.status_code == 200
        assert hs_res.json()["medications"] == ["Metformin 500mg"]

        ds_res = client.get(f"/api/doctors/patients/{assigned_patient.id}/diet-survey", headers=headers)
        assert ds_res.status_code == 200
        assert ds_res.json()["allergies"] == ["Peanuts"]

        # Unassigned patient access -> 403 Forbidden
        assert client.get(f"/api/doctors/patients/{unassigned_patient.id}", headers=headers).status_code == 403
        assert client.get(f"/api/doctors/patients/{unassigned_patient.id}/health-survey", headers=headers).status_code == 403
        assert client.get(f"/api/doctors/patients/{unassigned_patient.id}/diet-survey", headers=headers).status_code == 403

        # Doctor logout revokes session
        assert client.post("/api/doctors/logout", headers=headers).status_code == 200
        assert client.get("/api/doctors/patients", headers=headers).status_code == 401

    def test_unauthorized_and_patient_role_rejected(self, client, db_session):
        fake_patient = uuid.uuid4()
        assert client.get("/api/doctors/patients").status_code == 401
        assert client.get(f"/api/doctors/patients/{fake_patient}").status_code == 401
        assert client.get(f"/api/doctors/patients/{fake_patient}/health-survey").status_code == 401
        assert client.get(f"/api/doctors/patients/{fake_patient}/diet-survey").status_code == 401

        reg_res = client.post(
            "/api/auth/register",
            json={"full_name": "Patient Role", "email": "p-role@example.com", "password": "PatPass12!"},
        )
        pat_headers = {"Authorization": f"Bearer {reg_res.json()['access_token']}"}
        assert client.get("/api/doctors/patients", headers=pat_headers).status_code == 403
        assert client.get(f"/api/doctors/patients/{fake_patient}", headers=pat_headers).status_code == 403
