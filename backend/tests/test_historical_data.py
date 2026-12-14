import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy.exc import IntegrityError

from app.dependencies import hash_password, hash_token
from app.models import (
    Doctor,
    DoctorPatientAssignment,
    PatientQuarterlyHealthSnapshot,
    PatientSession,
    PatientWeeklyCompliance,
    User,
)


def _create_user_with_headers(db_session, role="patient", email=None):
    user = User(
        full_name=f"Test {role.title()}",
        email=email or f"{role}-{uuid.uuid4()}@example.com",
        password_hash=hash_password("StrongPass123!"),
        role=role,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()

    raw_token = f"tok-{uuid.uuid4()}"
    session = PatientSession(
        patient_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=datetime(2099, 1, 1, tzinfo=timezone.utc),
    )
    db_session.add(session)
    db_session.commit()
    return user, {"Authorization": f"Bearer {raw_token}"}


class TestHistoricalDataEndpoints:
    """Tests for patient preferences, food logs, compliance/health history, and security."""

    def test_patient_preferences_upsert_get_and_validation(
        self, client, sample_patient, auth_headers
    ):
        assert client.get("/api/patients/me/preferences", headers=auth_headers).status_code == 404

        res_create = client.put(
            "/api/patients/me/preferences",
            json={
                "fitness_goal": "maintain",
                "cuisine_preferences": ["south_indian", "north_indian"],
                "dietary_notes": "Prefer home-cooked meals",
            },
            headers=auth_headers,
        )
        assert res_create.status_code == 200
        body = res_create.json()
        assert body["patient_id"] == str(sample_patient.id)
        assert body["fitness_goal"] == "maintain"
        assert body["cuisine_preferences"] == ["south_indian", "north_indian"]

        res_get = client.get("/api/patients/me/preferences", headers=auth_headers)
        assert res_get.status_code == 200
        assert res_get.json()["fitness_goal"] == "maintain"

        # Blank fitness_goal rejected
        res_bad = client.put(
            "/api/patients/me/preferences",
            json={"fitness_goal": "   "},
            headers=auth_headers,
        )
        assert res_bad.status_code == 422

    def test_food_logs_crud_date_handling_and_validation(
        self, client, sample_patient, auth_headers
    ):
        # Naive datetime normalized to UTC, meal_category normalized to lowercase
        res1 = client.post(
            "/api/patients/me/food-logs",
            json={
                "food_name": "Idli",
                "cuisine_type": "south_indian",
                "meal_category": "Breakfast",
                "consumed_at": "2026-12-10T08:30:00",
                "quantity_value": 2,
                "quantity_unit": "pieces",
                "notes": "With sambar",
            },
            headers=auth_headers,
        )
        assert res1.status_code == 201
        log1 = res1.json()
        assert log1["meal_category"] == "breakfast"
        assert log1["patient_id"] == str(sample_patient.id)

        res2 = client.post(
            "/api/patients/me/food-logs",
            json={
                "food_name": "Khichdi",
                "cuisine_type": "north_indian",
                "meal_category": "dinner",
                "consumed_at": "2026-12-12T20:00:00+05:30",
                "quantity_value": 1.5,
                "quantity_unit": "bowl",
            },
            headers=auth_headers,
        )
        assert res2.status_code == 201

        # List ordered newest first
        res_list = client.get("/api/patients/me/food-logs", headers=auth_headers)
        assert res_list.status_code == 200
        items = res_list.json()
        assert len(items) == 2
        assert items[0]["food_name"] == "Khichdi"

        # Date range filter
        res_filtered = client.get(
            "/api/patients/me/food-logs",
            params={"start_date": "2026-12-11T00:00:00Z"},
            headers=auth_headers,
        )
        assert res_filtered.status_code == 200
        assert len(res_filtered.json()) == 1

        # Invalid date range -> 422
        res_bad_range = client.get(
            "/api/patients/me/food-logs",
            params={
                "start_date": "2026-12-15T00:00:00Z",
                "end_date": "2026-12-10T00:00:00Z",
            },
            headers=auth_headers,
        )
        assert res_bad_range.status_code == 422

        # Invalid meal_category and quantity <= 0 -> 422
        assert (
            client.post(
                "/api/patients/me/food-logs",
                json={
                    "food_name": "Poha",
                    "meal_category": "brunch",
                    "consumed_at": "2026-12-10T10:00:00Z",
                },
                headers=auth_headers,
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/patients/me/food-logs",
                json={
                    "food_name": "Poha",
                    "meal_category": "breakfast",
                    "consumed_at": "2026-12-10T10:00:00Z",
                    "quantity_value": 0,
                },
                headers=auth_headers,
            ).status_code
            == 422
        )

        # Delete own log
        res_del = client.delete(
            f"/api/patients/me/food-logs/{log1['id']}", headers=auth_headers
        )
        assert res_del.status_code == 200
        assert res_del.json()["deleted"] is True

    def test_patient_ownership_and_unauthenticated_access(
        self, client, db_session, sample_patient, auth_headers
    ):
        assert client.get("/api/patients/me/preferences").status_code == 401
        assert client.get("/api/patients/me/food-logs").status_code == 401

        res = client.post(
            "/api/patients/me/food-logs",
            json={
                "food_name": "Dosa",
                "meal_category": "breakfast",
                "consumed_at": "2026-12-10T08:00:00Z",
            },
            headers=auth_headers,
        )
        log_id = res.json()["id"]

        _, other_headers = _create_user_with_headers(db_session, role="patient")
        assert (
            client.delete(
                f"/api/patients/me/food-logs/{log_id}", headers=other_headers
            ).status_code
            == 403
        )
        assert (
            client.get("/api/patients/me/food-logs", headers=other_headers).json() == []
        )

    def test_doctor_readonly_access_to_assigned_patient_history(
        self, client, db_session, sample_patient, auth_headers
    ):
        # Seed patient preferences, food log, weekly compliance, and quarterly snapshot
        client.put(
            "/api/patients/me/preferences",
            json={"fitness_goal": "lose_weight"},
            headers=auth_headers,
        )
        client.post(
            "/api/patients/me/food-logs",
            json={
                "food_name": "Upma",
                "meal_category": "breakfast",
                "consumed_at": "2026-12-10T08:00:00Z",
            },
            headers=auth_headers,
        )
        db_session.add(
            PatientWeeklyCompliance(
                patient_id=sample_patient.id,
                iso_year=2026,
                week_of_year=50,
                month=12,
            )
        )
        db_session.add(
            PatientQuarterlyHealthSnapshot(
                patient_id=sample_patient.id,
                snapshot_year=2026,
                quarter=4,
                current_bmi=22.77,
            )
        )
        db_session.commit()

        # Patient cannot access doctor endpoints -> 403
        assert (
            client.get(
                f"/api/doctors/patients/{sample_patient.id}/food-logs",
                headers=auth_headers,
            ).status_code
            == 403
        )

        # Create approved doctor assigned to sample_patient
        doc_user, doc_headers = _create_user_with_headers(db_session, role="doctor")
        doctor = Doctor(
            user_id=doc_user.id,
            qualification="MD",
            specialization="Nutrition",
            license_number=f"LIC-{uuid.uuid4().hex[:8]}",
            verification_status="approved",
        )
        db_session.add(doctor)
        db_session.flush()
        db_session.add(
            DoctorPatientAssignment(
                doctor_id=doctor.id,
                patient_id=sample_patient.id,
                status="active",
            )
        )
        db_session.commit()

        assert (
            client.get(
                f"/api/doctors/patients/{sample_patient.id}/preferences",
                headers=doc_headers,
            ).status_code
            == 200
        )
        assert (
            len(
                client.get(
                    f"/api/doctors/patients/{sample_patient.id}/food-logs",
                    headers=doc_headers,
                ).json()
            )
            == 1
        )
        assert (
            len(
                client.get(
                    f"/api/doctors/patients/{sample_patient.id}/compliance-history",
                    headers=doc_headers,
                ).json()
            )
            == 1
        )
        assert (
            len(
                client.get(
                    f"/api/doctors/patients/{sample_patient.id}/health-snapshots",
                    headers=doc_headers,
                ).json()
            )
            == 1
        )

        # Unassigned patient -> 403
        other_patient, _ = _create_user_with_headers(db_session, role="patient")
        assert (
            client.get(
                f"/api/doctors/patients/{other_patient.id}/food-logs",
                headers=doc_headers,
            ).status_code
            == 403
        )

        # Doctor cannot modify patient historical records (read-only routes -> 405)
        assert (
            client.post(
                f"/api/doctors/patients/{sample_patient.id}/food-logs",
                json={
                    "food_name": "Poha",
                    "meal_category": "breakfast",
                    "consumed_at": "2026-12-10T08:00:00Z",
                },
                headers=doc_headers,
            ).status_code
            == 405
        )

        # Unapproved (pending) doctor cannot access protected endpoints -> 403
        pending_user, pending_headers = _create_user_with_headers(db_session, role="doctor")
        db_session.add(
            Doctor(
                user_id=pending_user.id,
                qualification="MBBS",
                specialization="Dietetics",
                license_number=f"LIC-{uuid.uuid4().hex[:8]}",
                verification_status="pending",
            )
        )
        db_session.commit()
        assert (
            client.get(
                f"/api/doctors/patients/{sample_patient.id}/food-logs",
                headers=pending_headers,
            ).status_code
            == 403
        )

    def test_data_integrity_duplicates_negative_quantity_missing_fields_and_invalid_refs(
        self, client, db_session, sample_patient, auth_headers
    ):
        # 1. Duplicate weekly compliance record violates UNIQUE(patient_id, iso_year, week_of_year)
        db_session.add(
            PatientWeeklyCompliance(
                patient_id=sample_patient.id,
                iso_year=2026,
                week_of_year=49,
                month=12,
            )
        )
        db_session.commit()
        db_session.add(
            PatientWeeklyCompliance(
                patient_id=sample_patient.id,
                iso_year=2026,
                week_of_year=49,
                month=12,
            )
        )
        with pytest.raises(IntegrityError):
            db_session.commit()
        db_session.rollback()

        # 2. Duplicate quarterly snapshot violates UNIQUE(patient_id, snapshot_year, quarter)
        db_session.add(
            PatientQuarterlyHealthSnapshot(
                patient_id=sample_patient.id,
                snapshot_year=2026,
                quarter=3,
                current_bmi=22.5,
            )
        )
        db_session.commit()
        db_session.add(
            PatientQuarterlyHealthSnapshot(
                patient_id=sample_patient.id,
                snapshot_year=2026,
                quarter=3,
                current_bmi=22.6,
            )
        )
        with pytest.raises(IntegrityError):
            db_session.commit()
        db_session.rollback()

        # 3. Negative quantity, invalid date, missing required fields -> 422
        assert (
            client.post(
                "/api/patients/me/food-logs",
                json={
                    "food_name": "Roti",
                    "meal_category": "dinner",
                    "consumed_at": "2026-12-10T20:00:00Z",
                    "quantity_value": -2,
                },
                headers=auth_headers,
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/patients/me/food-logs",
                json={
                    "food_name": "Roti",
                    "meal_category": "dinner",
                    "consumed_at": "not-a-date",
                },
                headers=auth_headers,
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/patients/me/food-logs",
                json={"food_name": "Roti"},
                headers=auth_headers,
            ).status_code
            == 422
        )

        # 4. Invalid patient UUID on doctor endpoint -> 422
        doc_user, doc_headers = _create_user_with_headers(db_session, role="doctor")
        db_session.add(
            Doctor(
                user_id=doc_user.id,
                qualification="MD",
                specialization="Nutrition",
                license_number=f"LIC-{uuid.uuid4().hex[:8]}",
                verification_status="approved",
            )
        )
        db_session.commit()
        assert (
            client.get(
                "/api/doctors/patients/not-a-uuid/food-logs",
                headers=doc_headers,
            ).status_code
            == 422
        )
