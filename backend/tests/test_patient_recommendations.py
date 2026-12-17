import uuid
from datetime import datetime, timezone

from app.dependencies import hash_password
from app.models import DoctorDietaryRecommendation, Notification, User


def _seed_admin_and_login(client, db_session, email: str = "v9_admin@nutricare.ai") -> dict:
    admin = User(
        full_name="V9 Admin",
        email=email,
        password_hash=hash_password("AdminPass123!"),
        role="admin",
        is_active=True,
    )
    db_session.add(admin)
    db_session.commit()

    res = client.post(
        "/api/admin/login",
        json={"email": email, "password": "AdminPass123!"},
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _register_patient(client, email: str, name: str = "V9 Patient") -> tuple[str, dict]:
    res = client.post(
        "/api/auth/register",
        json={
            "full_name": name,
            "email": email,
            "password": "PatientPass123!",
        },
    )
    assert res.status_code in (200, 201)
    data = res.json()
    return data["patient_id"], {"Authorization": f"Bearer {data['access_token']}"}


def _register_and_approve_doctor(
    client, admin_headers: dict, email: str, license_number: str
) -> tuple[str, dict]:
    reg = client.post(
        "/api/doctors/register",
        json={
            "full_name": "Dr. V9 Nutritionist",
            "email": email,
            "password": "DoctorPass123!",
            "qualification": "MD Clinical Nutrition",
            "specialization": "Therapeutic Dietetics",
            "license_number": license_number,
        },
    )
    assert reg.status_code == 200
    doctor_id = reg.json()["doctor_id"]

    app_res = client.post(
        f"/api/admin/doctors/{doctor_id}/approve",
        headers=admin_headers,
    )
    assert app_res.status_code == 200

    login_res = client.post(
        "/api/doctors/login",
        json={"email": email, "password": "DoctorPass123!"},
    )
    assert login_res.status_code == 200
    return doctor_id, {"Authorization": f"Bearer {login_res.json()['access_token']}"}


def _assign_patient(client, admin_headers: dict, patient_id: str, doctor_id: str):
    res = client.post(
        f"/api/admin/patients/{patient_id}/assign-doctor",
        json={"doctor_id": doctor_id},
        headers=admin_headers,
    )
    assert res.status_code == 200


class TestPatientDietaryRecommendations:
    def test_empty_recommendations_returns_200_list(self, client, db_session):
        _, patient_headers = _register_patient(client, "v9_empty@example.com")
        res = client.get("/api/patients/me/recommendations", headers=patient_headers)
        assert res.status_code == 200
        assert res.json() == []

    def test_patient_sees_submitted_and_updated_only_never_drafts_or_others(self, client, db_session):
        admin_headers = _seed_admin_and_login(client, db_session)
        patient1_id, patient1_headers = _register_patient(client, "v9_p1@example.com", "Patient One")
        patient2_id, patient2_headers = _register_patient(client, "v9_p2@example.com", "Patient Two")
        doctor_id, doctor_headers = _register_and_approve_doctor(
            client, admin_headers, "v9_doc@example.com", "LIC-V9-001"
        )
        _assign_patient(client, admin_headers, patient1_id, doctor_id)
        _assign_patient(client, admin_headers, patient2_id, doctor_id)

        # 1. Doctor creates a DRAFT for Patient 1 -> Patient 1 must NOT see it
        draft_res = client.post(
            f"/api/doctors/patients/{patient1_id}/recommendations",
            json={
                "title": "Hidden Draft Plan",
                "summary": "Still being drafted",
                "meals": [
                    {
                        "meal_type": "Breakfast",
                        "food_name": "Oats",
                    }
                ],
            },
            headers=doctor_headers,
        )
        assert draft_res.status_code == 201
        draft_id = draft_res.json()["id"]

        p1_list_before = client.get("/api/patients/me/recommendations", headers=patient1_headers)
        assert p1_list_before.status_code == 200
        assert p1_list_before.json() == []

        p1_draft_detail = client.get(
            f"/api/patients/me/recommendations/{draft_id}",
            headers=patient1_headers,
        )
        assert p1_draft_detail.status_code == 404

        # 2. Doctor creates and submits a recommendation for Patient 1
        sub_create = client.post(
            f"/api/doctors/patients/{patient1_id}/recommendations",
            json={
                "title": "Submitted Low-GI Plan",
                "summary": "Focus on whole grains and hydration.",
                "dietary_objective": "Glycemic stability",
                "start_date": "2026-12-17",
                "end_date": "2026-12-31",
                "doctor_comments": "Take 2.5L water daily.",
                "meals": [
                    {
                        "meal_type": "Breakfast",
                        "meal_time": "08:00 AM",
                        "food_name": "Vegetable Oats Porridge",
                        "quantity": 1.0,
                        "unit": "bowl",
                        "preparation_notes": "Low salt",
                        "additional_notes": "Add chia seeds",
                    },
                    {
                        "meal_type": "Dinner",
                        "meal_time": "07:30 PM",
                        "food_name": "Grilled Paneer Salad",
                        "quantity": 200.0,
                        "unit": "grams",
                    },
                ],
            },
            headers=doctor_headers,
        )
        assert sub_create.status_code == 201
        submitted_id = sub_create.json()["id"]

        submit_res = client.post(
            f"/api/doctors/patients/{patient1_id}/recommendations/{submitted_id}/submit",
            headers=doctor_headers,
        )
        assert submit_res.status_code == 200

        # Verify notification was created for Patient 1
        notifs = (
            db_session.query(Notification)
            .filter(Notification.user_id == uuid.UUID(patient1_id))
            .all()
        )
        assert len(notifs) == 1
        assert notifs[0].title == "New Dietary Recommendation"
        assert notifs[0].event_type == "dietary_recommendation_submitted"

        # 3. Create an UPDATED recommendation record for Patient 1 to verify UPDATED visibility
        upd_rec = DoctorDietaryRecommendation(
            patient_id=uuid.UUID(patient1_id),
            doctor_id=uuid.UUID(doctor_id),
            title="Updated Renal-Friendly Plan",
            summary="Adjusted potassium targets.",
            status="UPDATED",
            submitted_at=datetime.now(timezone.utc),
        )
        db_session.add(upd_rec)
        db_session.commit()

        # Patient 1 sees SUBMITTED and UPDATED (2 items), never DRAFT
        p1_list = client.get("/api/patients/me/recommendations", headers=patient1_headers)
        assert p1_list.status_code == 200
        items = p1_list.json()
        assert len(items) == 2
        statuses = {item["status"] for item in items}
        assert statuses == {"SUBMITTED", "UPDATED"}

        # Detail endpoint returns full metadata & meals
        p1_detail = client.get(
            f"/api/patients/me/recommendations/{submitted_id}",
            headers=patient1_headers,
        )
        assert p1_detail.status_code == 200
        detail = p1_detail.json()
        assert detail["recommendation_id"] == submitted_id
        assert detail["title"] == "Submitted Low-GI Plan"
        assert detail["doctor_name"] == "Dr. V9 Nutritionist"
        assert detail["doctor_specialization"] == "Therapeutic Dietetics"
        assert len(detail["meals"]) == 2
        assert detail["meals"][0]["meal_type"] == "Breakfast"
        assert detail["meals"][0]["food_name"] == "Vegetable Oats Porridge"
        assert detail["meals"][0]["additional_notes"] == "Add chia seeds"

        # 4. Patient 2 cannot access Patient 1's submitted recommendation
        p2_forbidden = client.get(
            f"/api/patients/me/recommendations/{submitted_id}",
            headers=patient2_headers,
        )
        assert p2_forbidden.status_code == 404

        # 5. Nonexistent recommendation returns 404
        missing = client.get(
            f"/api/patients/me/recommendations/{uuid.uuid4()}",
            headers=patient1_headers,
        )
        assert missing.status_code == 404

        # 6. Doctor and Admin cannot access patient recommendation endpoints (403)
        assert (
            client.get("/api/patients/me/recommendations", headers=doctor_headers).status_code
            == 403
        )
        assert (
            client.get(
                f"/api/patients/me/recommendations/{submitted_id}",
                headers=doctor_headers,
            ).status_code
            == 403
        )
        assert (
            client.get("/api/patients/me/recommendations", headers=admin_headers).status_code
            == 403
        )
        assert (
            client.get(
                f"/api/patients/me/recommendations/{submitted_id}",
                headers=admin_headers,
            ).status_code
            == 403
        )
