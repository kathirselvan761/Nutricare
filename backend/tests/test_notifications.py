import uuid
from datetime import datetime, timedelta, timezone

import httpx

from app.dependencies import hash_password, hash_token
from app.models import (
    DeviceToken,
    Doctor,
    DoctorPatientAssignment,
    PatientSession,
    User,
)
from app.services import fcm_service


def _create_user_with_session(db_session, role="patient", expired=False):
    user = User(
        full_name=f"{role.title()} User",
        email=f"{role}-{uuid.uuid4()}@example.com",
        password_hash=hash_password("StrongPass123!"),
        role=role,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()

    raw_token = f"notif-tok-{uuid.uuid4()}"
    expires_at = (
        datetime.now(timezone.utc) - timedelta(hours=1)
        if expired
        else datetime(2099, 1, 1, tzinfo=timezone.utc)
    )
    db_session.add(
        PatientSession(
            patient_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=expires_at,
        )
    )
    db_session.commit()
    return user, {"Authorization": f"Bearer {raw_token}"}


class TestNotificationSystem:
    """Tests for role-based notifications, FCM tokens, preferences, and isolation."""

    def test_patient_notification_lifecycle_unread_count_and_isolation(
        self, client, db_session, sample_patient, auth_headers
    ):
        # Create two patient notifications
        r1 = client.post(
            "/api/notifications",
            json={
                "event_type": "meal_reminder",
                "title": "Breakfast Reminder",
                "message": "Time for a balanced breakfast.",
            },
            headers=auth_headers,
        )
        assert r1.status_code == 201
        n1_id = r1.json()["id"]

        r2 = client.post(
            "/api/notifications",
            json={
                "event_type": "water_reminder",
                "title": "Hydration Check",
                "message": "Drink a glass of water.",
            },
            headers=auth_headers,
        )
        assert r2.status_code == 201

        # Unread count == 2
        unread = client.get("/api/notifications/unread-count", headers=auth_headers)
        assert unread.status_code == 200
        assert unread.json()["unread_count"] == 2

        # List notifications
        listed = client.get("/api/notifications", headers=auth_headers)
        assert listed.status_code == 200
        assert len(listed.json()["notifications"]) == 2
        assert listed.json()["unread_count"] == 2

        # Mark first as read -> unread count becomes 1
        mark = client.patch(f"/api/notifications/{n1_id}/read", headers=auth_headers)
        assert mark.status_code == 200
        assert mark.json()["is_read"] is True
        assert (
            client.get("/api/notifications/unread-count", headers=auth_headers).json()[
                "unread_count"
            ]
            == 1
        )

        # User isolation: another patient cannot mark-read, delete, or see sample_patient's items
        _, other_headers = _create_user_with_session(db_session, role="patient")
        assert (
            client.patch(
                f"/api/notifications/{n1_id}/read", headers=other_headers
            ).status_code
            == 403
        )
        assert (
            client.delete(
                f"/api/notifications/{n1_id}", headers=other_headers
            ).status_code
            == 403
        )
        assert (
            client.get("/api/notifications", headers=other_headers).json()["notifications"]
            == []
        )

        # Owner deletes notification
        assert (
            client.delete(f"/api/notifications/{n1_id}", headers=auth_headers).status_code
            == 200
        )

    def test_doctor_and_admin_role_events_and_ai_prediction_blocked(
        self, client, db_session, sample_patient, auth_headers
    ):
        # AI prediction notifications must be rejected
        assert (
            client.post(
                "/api/notifications",
                json={
                    "event_type": "ai_prediction_ready",
                    "title": "AI",
                    "message": "Blocked",
                },
                headers=auth_headers,
            ).status_code
            == 422
        )

        # Patient cannot send notifications to another user
        other_patient, _ = _create_user_with_session(db_session, role="patient")
        assert (
            client.post(
                "/api/notifications",
                json={
                    "target_user_id": str(other_patient.id),
                    "event_type": "meal_reminder",
                    "title": "Nope",
                    "message": "Forbidden",
                },
                headers=auth_headers,
            ).status_code
            == 403
        )

        # Approved doctor can receive doctor events & notify assigned patient
        doc_user, doc_headers = _create_user_with_session(db_session, role="doctor")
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
            client.post(
                "/api/notifications",
                json={
                    "event_type": "patient_assigned",
                    "title": "New Patient Assigned",
                    "message": "A patient has been assigned to you.",
                },
                headers=doc_headers,
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/notifications",
                json={
                    "target_user_id": str(sample_patient.id),
                    "event_type": "appointment_update",
                    "title": "Appointment Confirmed",
                    "message": "Your consultation is scheduled.",
                },
                headers=doc_headers,
            ).status_code
            == 201
        )
        # Unassigned patient rejected -> 403
        assert (
            client.post(
                "/api/notifications",
                json={
                    "target_user_id": str(other_patient.id),
                    "event_type": "appointment_update",
                    "title": "Appointment",
                    "message": "Blocked",
                },
                headers=doc_headers,
            ).status_code
            == 403
        )

        # Admin events
        _, admin_headers = _create_user_with_session(db_session, role="admin")
        assert (
            client.post(
                "/api/notifications",
                json={
                    "event_type": "doctor_approval_request",
                    "title": "Doctor Approval Pending",
                    "message": "Review new doctor registration.",
                },
                headers=admin_headers,
            ).status_code
            == 201
        )

    def test_fcm_token_registration_push_delivery_and_invalid_token_cleanup(
        self, client, db_session, sample_patient, auth_headers, monkeypatch
    ):
        # Register token
        reg = client.post(
            "/api/notifications/device-tokens",
            json={"fcm_token": "fcm-device-token-valid-12345", "platform": "android"},
            headers=auth_headers,
        )
        assert reg.status_code == 200
        assert reg.json()["is_active"] is True

        # Register a second stale token that FCM will mark UNREGISTERED (404)
        db_session.add(
            DeviceToken(
                user_id=sample_patient.id,
                fcm_token="fcm-device-token-stale-99999",
                platform="android",
                is_active=True,
            )
        )
        db_session.commit()

        monkeypatch.setenv("FIREBASE_PROJECT_ID", "nutricare-test-proj")
        monkeypatch.setenv("FIREBASE_ACCESS_TOKEN", "test-oauth-bearer")

        sent_tokens: list[str] = []
        real_client = httpx.Client

        def handler(request: httpx.Request) -> httpx.Response:
            import json as _json

            body = _json.loads(request.content.decode("utf-8"))
            tok = body["message"]["token"]
            sent_tokens.append(tok)
            if "stale" in tok:
                return httpx.Response(404, json={"error": {"status": "NOT_FOUND"}})
            return httpx.Response(200, json={"name": "projects/nutricare-test-proj/messages/1"})

        transport = httpx.MockTransport(handler)
        monkeypatch.setattr(
            fcm_service.httpx,
            "Client",
            lambda *args, **kwargs: real_client(transport=transport, **kwargs),
        )

        res = client.post(
            "/api/notifications",
            json={
                "event_type": "survey_reminder",
                "title": "Survey Reminder",
                "message": "Update your health survey.",
            },
            headers=auth_headers,
        )
        assert res.status_code == 201
        assert set(sent_tokens) == {
            "fcm-device-token-valid-12345",
            "fcm-device-token-stale-99999",
        }

        stale_row = (
            db_session.query(DeviceToken)
            .filter(DeviceToken.fcm_token == "fcm-device-token-stale-99999")
            .first()
        )
        assert stale_row.is_active is False

    def test_preferences_and_session_expiration(
        self, client, db_session, auth_headers
    ):
        # Upsert preferences with configurable meal times & water interval
        pref_res = client.put(
            "/api/notifications/preferences",
            json={
                "push_enabled": True,
                "meal_reminders_enabled": True,
                "breakfast_time": "08:15",
                "lunch_time": "13:00",
                "dinner_time": "20:30",
                "water_interval_minutes": 90,
            },
            headers=auth_headers,
        )
        assert pref_res.status_code == 200
        assert pref_res.json()["breakfast_time"] == "08:15"
        assert pref_res.json()["water_interval_minutes"] == 90

        # Invalid HH:MM -> 422
        assert (
            client.put(
                "/api/notifications/preferences",
                json={"breakfast_time": "25:99"},
                headers=auth_headers,
            ).status_code
            == 422
        )

        # Expired session -> 401
        _, expired_headers = _create_user_with_session(
            db_session, role="patient", expired=True
        )
        assert (
            client.get("/api/notifications", headers=expired_headers).status_code
            == 401
        )
        assert (
            client.get(
                "/api/notifications/unread-count", headers=expired_headers
            ).status_code
            == 401
        )
