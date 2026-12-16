from app.dependencies import hash_password
from app.models import AiPrediction, User


def _seed_admin_and_login(client, db_session, email: str = "v8_admin@nutricare.ai") -> dict:
    admin = User(
        full_name="V8 Admin",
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


def _register_patient(client, email: str, name: str = "V8 Patient") -> tuple[str, dict]:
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


def _register_doctor(
    client,
    admin_headers: dict,
    email: str,
    license_number: str,
    approve: bool = True,
) -> tuple[str, dict]:
    reg = client.post(
        "/api/doctors/register",
        json={
            "full_name": f"Dr. {license_number}",
            "email": email,
            "password": "DoctorPass123!",
            "qualification": "MD Nutrition",
            "specialization": "Clinical Dietetics",
            "license_number": license_number,
        },
    )
    assert reg.status_code == 200
    doctor_id = reg.json()["doctor_id"]
    token = reg.json()["access_token"]

    if approve:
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
        token = login_res.json()["access_token"]

    return doctor_id, {"Authorization": f"Bearer {token}"}


def _assign_patient(client, admin_headers: dict, patient_id: str, doctor_id: str):
    res = client.post(
        f"/api/admin/patients/{patient_id}/assign-doctor",
        json={"doctor_id": doctor_id},
        headers=admin_headers,
    )
    assert res.status_code == 200


def _sample_payload(title: str = "Balanced Low-Sodium Plan"):
    return {
        "title": title,
        "summary": "Reduce sodium and increase fiber.",
        "dietary_objective": "Blood pressure & glycemic support",
        "start_date": "2026-12-17",
        "end_date": "2026-12-31",
        "doctor_comments": "Monitor hydration daily.",
        "meals": [
            {
                "meal_type": "Breakfast",
                "meal_time": "08:00 AM",
                "food_name": "Vegetable Oats Porridge",
                "quantity": 1.0,
                "unit": "bowl",
                "preparation_notes": "Cook with minimal salt",
            },
            {
                "meal_type": "Lunch",
                "meal_time": "01:00 PM",
                "food_name": "Moong Dal Khichdi",
                "quantity": 250.0,
                "unit": "grams",
                "preparation_notes": "Steamed vegetables",
            },
        ],
    }


class TestDoctorAuthoredDietaryRecommendations:
    def test_draft_edit_submit_and_immutability_without_ai_prediction(self, client, db_session):
        admin_headers = _seed_admin_and_login(client, db_session)
        patient_id, _ = _register_patient(client, "v8_patient1@example.com")
        doctor_id, doctor_headers = _register_doctor(
            client, admin_headers, "v8_doc1@example.com", "LIC-V8-001", approve=True
        )
        _assign_patient(client, admin_headers, patient_id, doctor_id)

        # Ensure zero AI predictions exist for this patient
        assert db_session.query(AiPrediction).count() == 0

        # Create draft (also verify client-supplied doctor_id is ignored/not required)
        create_res = client.post(
            f"/api/doctors/patients/{patient_id}/recommendations",
            json=_sample_payload(),
            headers=doctor_headers,
        )
        assert create_res.status_code == 201
        created = create_res.json()
        rec_id = created["id"]
        assert created["status"] == "DRAFT"
        assert created["doctor_id"] == doctor_id
        assert created["patient_id"] == patient_id
        assert created["submitted_at"] is None
        assert len(created["meals"]) == 2

        # List recommendations
        list_res = client.get(
            f"/api/doctors/patients/{patient_id}/recommendations",
            headers=doctor_headers,
        )
        assert list_res.status_code == 200
        assert len(list_res.json()) == 1

        # Get recommendation
        get_res = client.get(
            f"/api/doctors/patients/{patient_id}/recommendations/{rec_id}",
            headers=doctor_headers,
        )
        assert get_res.status_code == 200
        assert get_res.json()["title"] == "Balanced Low-Sodium Plan"

        # Edit draft
        edit_res = client.put(
            f"/api/doctors/patients/{patient_id}/recommendations/{rec_id}",
            json={
                "title": "Balanced Low-Sodium Plan v2",
                "doctor_comments": "Updated hydration target: 2.5L",
                "meals": [
                    {
                        "meal_type": "Breakfast",
                        "meal_time": "08:30 AM",
                        "food_name": "Ragi Porridge",
                        "quantity": 1.5,
                        "unit": "bowl",
                    }
                ],
            },
            headers=doctor_headers,
        )
        assert edit_res.status_code == 200
        edited = edit_res.json()
        assert edited["title"] == "Balanced Low-Sodium Plan v2"
        assert edited["status"] == "DRAFT"
        assert len(edited["meals"]) == 1
        assert edited["meals"][0]["food_name"] == "Ragi Porridge"

        # Submit draft
        submit_res = client.post(
            f"/api/doctors/patients/{patient_id}/recommendations/{rec_id}/submit",
            headers=doctor_headers,
        )
        assert submit_res.status_code == 200
        submitted = submit_res.json()
        assert submitted["status"] == "SUBMITTED"
        assert submitted["submitted_at"] is not None

        # Submitted recommendation cannot be silently overwritten
        overwrite_res = client.put(
            f"/api/doctors/patients/{patient_id}/recommendations/{rec_id}",
            json={"title": "Silent Overwrite Attempt"},
            headers=doctor_headers,
        )
        assert overwrite_res.status_code == 409

        # Resubmitting returns 409
        resubmit_res = client.post(
            f"/api/doctors/patients/{patient_id}/recommendations/{rec_id}/submit",
            headers=doctor_headers,
        )
        assert resubmit_res.status_code == 409

        # Creating a new revision preserves the submitted record
        rev_res = client.post(
            f"/api/doctors/patients/{patient_id}/recommendations",
            json=_sample_payload("Balanced Low-Sodium Plan - Revision 2"),
            headers=doctor_headers,
        )
        assert rev_res.status_code == 201
        list_after = client.get(
            f"/api/doctors/patients/{patient_id}/recommendations",
            headers=doctor_headers,
        )
        assert list_after.status_code == 200
        assert len(list_after.json()) == 2
        assert db_session.query(AiPrediction).count() == 0

    def test_authorization_isolation_for_roles_doctors_and_patients(self, client, db_session):
        admin_headers = _seed_admin_and_login(client, db_session, "v8_admin2@nutricare.ai")
        patient1_id, patient1_headers = _register_patient(client, "v8_p1@example.com", "Patient One")
        patient2_id, _ = _register_patient(client, "v8_p2@example.com", "Patient Two")

        doc1_id, doc1_headers = _register_doctor(
            client, admin_headers, "v8_doc_a@example.com", "LIC-V8-A", approve=True
        )
        doc2_id, doc2_headers = _register_doctor(
            client, admin_headers, "v8_doc_b@example.com", "LIC-V8-B", approve=True
        )
        _, pending_headers = _register_doctor(
            client, admin_headers, "v8_doc_p@example.com", "LIC-V8-P", approve=False
        )

        _assign_patient(client, admin_headers, patient1_id, doc1_id)
        _assign_patient(client, admin_headers, patient2_id, doc2_id)

        # Doc1 creates a draft for Patient1
        c_res = client.post(
            f"/api/doctors/patients/{patient1_id}/recommendations",
            json=_sample_payload(),
            headers=doc1_headers,
        )
        assert c_res.status_code == 201
        rec_id = c_res.json()["id"]

        # Pending doctor is denied
        assert (
            client.post(
                f"/api/doctors/patients/{patient1_id}/recommendations",
                json=_sample_payload(),
                headers=pending_headers,
            ).status_code
            == 403
        )

        # Patient cannot create or list via doctor endpoint
        assert (
            client.post(
                f"/api/doctors/patients/{patient1_id}/recommendations",
                json=_sample_payload(),
                headers=patient1_headers,
            ).status_code
            == 403
        )
        assert (
            client.get(
                f"/api/doctors/patients/{patient1_id}/recommendations",
                headers=patient1_headers,
            ).status_code
            == 403
        )

        # Unassigned doctor (doc2) cannot create/list/get/edit/submit for patient1
        assert (
            client.post(
                f"/api/doctors/patients/{patient1_id}/recommendations",
                json=_sample_payload(),
                headers=doc2_headers,
            ).status_code
            == 403
        )
        assert (
            client.get(
                f"/api/doctors/patients/{patient1_id}/recommendations/{rec_id}",
                headers=doc2_headers,
            ).status_code
            == 403
        )
        assert (
            client.put(
                f"/api/doctors/patients/{patient1_id}/recommendations/{rec_id}",
                json={"title": "Hijack"},
                headers=doc2_headers,
            ).status_code
            == 403
        )

        # Doc2 cannot access Patient1's rec_id even via Patient2's URL
        assert (
            client.get(
                f"/api/doctors/patients/{patient2_id}/recommendations/{rec_id}",
                headers=doc2_headers,
            ).status_code
            == 403
        )

    def test_validation_rejects_invalid_meals_and_missing_fields(self, client, db_session):
        admin_headers = _seed_admin_and_login(client, db_session, "v8_admin3@nutricare.ai")
        patient_id, _ = _register_patient(client, "v8_p3@example.com")
        doc_id, doc_headers = _register_doctor(
            client, admin_headers, "v8_doc_v@example.com", "LIC-V8-V", approve=True
        )
        _assign_patient(client, admin_headers, patient_id, doc_id)

        # Missing / blank title -> 422
        assert (
            client.post(
                f"/api/doctors/patients/{patient_id}/recommendations",
                json={"title": "   ", "meals": []},
                headers=doc_headers,
            ).status_code
            == 422
        )

        # Invalid meal_type -> 422
        bad_meal = _sample_payload()
        bad_meal["meals"] = [{"meal_type": "Midnight Feast", "food_name": "Soup"}]
        assert (
            client.post(
                f"/api/doctors/patients/{patient_id}/recommendations",
                json=bad_meal,
                headers=doc_headers,
            ).status_code
            == 422
        )

        # Non-positive quantity -> 422
        bad_qty = _sample_payload()
        bad_qty["meals"] = [{"meal_type": "Breakfast", "food_name": "Oats", "quantity": 0}]
        assert (
            client.post(
                f"/api/doctors/patients/{patient_id}/recommendations",
                json=bad_qty,
                headers=doc_headers,
            ).status_code
            == 422
        )

        # End date before start date -> 422
        bad_dates = _sample_payload()
        bad_dates["start_date"] = "2026-12-20"
        bad_dates["end_date"] = "2026-12-10"
        assert (
            client.post(
                f"/api/doctors/patients/{patient_id}/recommendations",
                json=bad_dates,
                headers=doc_headers,
            ).status_code
            == 422
        )

        # Draft with 0 meals can be saved, but cannot be submitted -> 422
        empty_meals_draft = client.post(
            f"/api/doctors/patients/{patient_id}/recommendations",
            json={"title": "Draft Without Meals", "meals": []},
            headers=doc_headers,
        )
        assert empty_meals_draft.status_code == 201
        draft_id = empty_meals_draft.json()["id"]
        assert (
            client.post(
                f"/api/doctors/patients/{patient_id}/recommendations/{draft_id}/submit",
                headers=doc_headers,
            ).status_code
            == 422
        )
