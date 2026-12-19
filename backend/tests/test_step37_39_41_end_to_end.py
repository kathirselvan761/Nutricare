import uuid

import httpx
import pytest

from app.main import app
from app.models import (
    ChatMessage,
    ChatSession,
    DietaryMonitoringLog,
    Doctor,
    DoctorPatientAssignment,
    DoctorReviewDecision,
    DoctorReviewRequest,
    EducationalMealPlan,
    FeedbackRecord,
    FoodActionSuggestion,
    FoodAnalysisRecord,
    FoodLog,
    MealPlanItem,
    Notification,
    User,
)
from app.dependencies import hash_password
from app.routers.chatbot_proxy import ChatbotProxyClient, get_chatbot_proxy_client


def _rich_mock_transport():
    def handler(request: httpx.Request):
        path = request.url.path
        if path == "/api/v1/chatbot/integrated/complete-analysis":
            return httpx.Response(
                200,
                json={
                    "success": True,
                    "mode": "RESEARCH_ONLY",
                    "emergency": False,
                    "detected_language": "english",
                    "response_language": "english",
                    "intent": "meal_plan_guidance",
                    "recommendation_engine_available": True,
                    "unified_database_record_count": 1512,
                    "current_food_analysis": {
                        "status": "ANALYSED",
                        "analysed_foods": [
                            {"food_id": "INDB:ASC001", "food_name": "Steamed Idli"},
                            {"food_name": "Sweetened Fruit Juice"},
                        ],
                        "missing_information": ["Laboratory HbA1c pending clinical review."],
                    },
                    "food_actions": {
                        "status": "REVIEW_REQUIRED",
                        "action_counts": {"BLOCK_OR_AVOID": 1},
                        "evaluated_foods": [
                            {
                                "food_name": "Steamed Idli",
                                "recommended_action": "RETAIN_CANDIDATE",
                                "review_status": "REVIEW_REQUIRED",
                                "reason": "Moderate carbohydrate portion acceptable with balanced meal.",
                                "warnings": ["Monitor portion size."],
                                "modifications": [],
                                "alternatives": [],
                                "evidence_status": "SYNTHETIC_TEST_RULE",
                            },
                            {
                                "food_name": "Deep Fried Parotta",
                                "recommended_action": "MODIFY_CANDIDATE",
                                "review_status": "REVIEW_REQUIRED",
                                "reason": "High saturated fat preparation.",
                                "warnings": ["Modify preparation method."],
                                "modifications": ["Switch to steamed / low-oil preparation"],
                                "alternatives": [],
                                "evidence_status": "SYNTHETIC_TEST_RULE",
                            },
                            {
                                "food_name": "White Rice",
                                "recommended_action": "REDUCE_CANDIDATE",
                                "review_status": "REVIEW_REQUIRED",
                                "reason": "High glycemic load.",
                                "warnings": ["Reduce portion by 50%"],
                                "modifications": ["Halve white rice portion"],
                                "alternatives": [],
                                "evidence_status": "SYNTHETIC_TEST_RULE",
                            },
                            {
                                "food_name": "Added Sugar Tea",
                                "recommended_action": "REPLACE_CANDIDATE",
                                "review_status": "REVIEW_REQUIRED",
                                "reason": "Added sugar exceeds threshold.",
                                "warnings": ["Replace sweetened drink"],
                                "modifications": [],
                                "alternatives": [{"alternative": "Unsweetened Herbal Tea"}],
                                "evidence_status": "SYNTHETIC_TEST_RULE",
                            },
                            {
                                "food_name": "Sweetened Fruit Juice",
                                "recommended_action": "BLOCK_OR_AVOID",
                                "review_status": "BLOCKED",
                                "reason": "Allergen safety status NOT_ESTABLISHED.",
                                "warnings": ["Allergen status unknown"],
                                "modifications": [],
                                "alternatives": [],
                                "evidence_status": "SOFTWARE_SAFETY_INFRASTRUCTURE",
                            },
                        ],
                    },
                    "daily_meal_plan": {
                        "status": "INSUFFICIENT_EVIDENCE",
                        "blocked_reasons": ["UNKNOWN_ALLERGEN_STATUS across 1512 real DB rows"],
                    },
                    "weekly_meal_plan": {"status": "INSUFFICIENT_EVIDENCE"},
                    "chatbot_educational_meal_suggestions": {
                        "status": "PROVISIONAL_EDUCATIONAL_REFERENCE_PENDING_IFCT",
                        "meals": {
                            "breakfast": [{"food_name": "Ragi Dosai", "portion": "2 small"}],
                            "lunch": [{"food_name": "Kambu Sadam", "portion": "1 cup"}],
                        },
                        "safety_notes": ["Verify allergens with clinician."],
                    },
                    "chatbot_response": "Educational food summary prepared pending doctor review.",
                    "doctor_review_contract": {
                        "approval_state": "PENDING_DOCTOR_REVIEW",
                        "pending_action_count": 5,
                        "blocked_food_count": 1,
                        "missing_information": ["Laboratory HbA1c pending clinical review."],
                        "review_checklist": ["Verify allergen profile", "Check medications"],
                    },
                    "monitoring_notification_contract": {
                        "title": "NutriCare AI: Research Dietary Log Update",
                        "message": "Your logged meal analysis is ready for doctor review.",
                    },
                    "clinical_use_allowed": False,
                    "disclaimer": "Educational research preview only; not for clinical use.",
                },
            )
        if path == "/api/v1/chatbot/sessions":
            if request.method == "POST":
                return httpx.Response(200, json={"session_id": "sess-e2e-1", "title": "Diet Q&A", "language": "english"})
            return httpx.Response(200, json=[{"session_id": "sess-e2e-1", "title": "Diet Q&A", "language": "english"}])
        if path == "/api/v1/chatbot/sessions/sess-e2e-1/messages":
            return httpx.Response(
                200,
                json={
                    "session_id": "sess-e2e-1",
                    "user_message": {"message_id": "msg-u-1", "content": "Is ragi safe?", "detected_language": "english"},
                    "assistant_message": {
                        "message_id": "msg-a-1",
                        "content": "Ragi is a traditional millet; please review portions with your clinician.",
                        "detected_language": "english",
                        "intent": "tamil_nadu_food_guidance",
                        "response_type": "educational_guidance",
                        "citations": [{"citation_id": "C1", "document_id": "who_healthy_diet"}],
                    },
                },
            )
        if path == "/api/v1/chatbot/feedback":
            return httpx.Response(200, json={"feedback_id": "fb-e2e-1", "status": "recorded"})
        return httpx.Response(404, json={"detail": "Not found"})

    return httpx.MockTransport(handler)


def _create_user_and_token(client, db_session, *, role: str, email: str, approved_doctor: bool = True):
    user = User(
        id=uuid.uuid4(),
        full_name=f"{role.title()} User",
        email=email,
        password_hash=hash_password("StrongPass123!"),
        role=role,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    doctor = None
    if role == "doctor":
        doctor = Doctor(
            id=uuid.uuid4(),
            user_id=user.id,
            qualification="MBBS, MD",
            specialization="Clinical Nutrition",
            license_number=f"LIC-{uuid.uuid4().hex[:8]}",
            verification_status="approved" if approved_doctor else "pending",
        )
        db_session.add(doctor)
    db_session.commit()

    if role == "admin":
        res = client.post("/api/admin/login", json={"email": email, "password": "StrongPass123!"})
    elif role == "doctor":
        res = client.post("/api/doctors/login", json={"email": email, "password": "StrongPass123!"})
    else:
        res = client.post("/api/auth/login", json={"email": email, "password": "StrongPass123!"})
    return user, doctor, res


def test_complete_end_to_end_nutrition_doctor_review_and_notifications(client, db_session):
    proxy = ChatbotProxyClient(
        base_url="https://chatbot.test",
        service_key="test-service-key-123456",
        transport=_rich_mock_transport(),
    )
    app.dependency_overrides[get_chatbot_proxy_client] = lambda: proxy

    try:
        # 1. Admin, Approved Doctor, Unassigned Doctor, Patient
        _, _, admin_login = _create_user_and_token(client, db_session, role="admin", email="admin-e2e@nutricare.ai")
        admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

        doc_user, doc_row, doc_login = _create_user_and_token(client, db_session, role="doctor", email="doc-e2e@nutricare.ai", approved_doctor=True)
        doc_headers = {"Authorization": f"Bearer {doc_login.json()['access_token']}"}

        _, _, unassigned_doc_login = _create_user_and_token(client, db_session, role="doctor", email="doc-other@nutricare.ai", approved_doctor=True)
        unassigned_headers = {"Authorization": f"Bearer {unassigned_doc_login.json()['access_token']}"}

        reg = client.post(
            "/api/auth/register",
            json={"full_name": "E2E Patient", "email": "patient-e2e@nutricare.ai", "password": "PatientPass123!"},
        )
        assert reg.status_code == 200
        patient_id = reg.json()["patient_id"]
        patient_headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        # Self-assignment blocked
        assert client.post(
            "/api/admin/assignments",
            headers=admin_headers,
            json={"doctor_id": str(doc_row.id), "patient_id": str(doc_user.id)},
        ).status_code in (400, 404)

        # Assign patient to approved doctor
        assign = client.post(
            "/api/admin/assignments",
            headers=admin_headers,
            json={"doctor_id": str(doc_row.id), "patient_id": patient_id},
        )
        assert assign.status_code == 200

        # Complete surveys
        assert client.post(
            "/api/health-surveys/",
            headers=patient_headers,
            json={
                "age": 48,
                "gender": "Female",
                "height_cm": 160.0,
                "weight_kg": 72.0,
                "diagnosed_conditions": ["type2_diabetes", "hypertension"],
                "medications": ["metformin"],
                "activity_level": "moderate",
            },
        ).status_code == 200
        assert client.post(
            "/api/diet-surveys/",
            headers=patient_headers,
            json={
                "food_preference": "vegetarian",
                "allergies": ["peanut"],
                "dietary_restrictions": ["low_sodium"],
                "meals_per_day": 3,
                "water_intake_ml": 2000,
            },
        ).status_code == 200

        # 2. Food log + Integrated Complete Analysis
        log_res = client.post(
            "/api/nutrition/food-logs",
            headers=patient_headers,
            json={"meal_date": "2026-12-17", "meal_type": "breakfast", "food_name": "Steamed Idli", "quantity": 120.0, "quantity_unit": "g"},
        )
        assert log_res.status_code == 200
        assert len(client.get("/api/nutrition/food-logs", headers=patient_headers).json()) == 1

        analysis_res = client.post(
            "/api/nutrition/complete-analysis",
            headers=patient_headers,
            json={"query": "Analyze my breakfast", "plan_scope": "daily", "submit_for_doctor_review": True},
        )
        assert analysis_res.status_code == 200
        body = analysis_res.json()
        assert body["clinical_use_allowed"] is False
        assert body["patient_facing_rag_allowed"] is False
        assert body["approval_state"] == "PENDING_DOCTOR_REVIEW"
        review_id = body["review_request_id"]
        assert review_id is not None

        # Verify DB persistence of all 5 food action categories
        actions_db = db_session.query(FoodActionSuggestion).all()
        assert {a.recommended_action for a in actions_db} == {
            "RETAIN_CANDIDATE",
            "MODIFY_CANDIDATE",
            "REDUCE_CANDIDATE",
            "REPLACE_CANDIDATE",
            "BLOCK_OR_AVOID",
        }
        assert len(client.get("/api/nutrition/analysis", headers=patient_headers).json()) == 1
        assert len(client.get("/api/nutrition/meal-plans", headers=patient_headers).json()) == 1

        # 3. Doctor RBAC & Review Decision workflow
        assert client.get("/api/doctors/reviews", headers=unassigned_headers).json() == []
        assert client.post(
            f"/api/doctors/reviews/{review_id}/decision",
            headers=unassigned_headers,
            json={"decision": "approve", "clinical_notes": "Should fail unassigned"},
        ).status_code == 403
        # Patient cannot access doctor endpoint
        assert client.get("/api/doctors/reviews", headers=patient_headers).status_code == 403

        doc_queue = client.get("/api/doctors/reviews", headers=doc_headers)
        assert doc_queue.status_code == 200
        assert len(doc_queue.json()) == 1

        doc_food = client.get(f"/api/doctors/patients/{patient_id}/food-analysis", headers=doc_headers)
        assert doc_food.status_code == 200
        assert len(doc_food.json()["analyses"]) == 1

        # Submit approval decision
        dec_res = client.post(
            f"/api/doctors/reviews/{review_id}/decision",
            headers=doc_headers,
            json={
                "decision": "approve",
                "clinical_notes": "Educational review signed off for diabetes discussion; clinical lock remains.",
                "requested_modifications": [],
            },
        )
        assert dec_res.status_code == 200
        dec_body = dec_res.json()
        assert dec_body["approval_state"] == "APPROVED_FOR_EDUCATIONAL_REVIEW"
        # System clinical lock CANNOT be overridden by doctor sign-off
        assert dec_body["clinical_use_allowed"] is False

        # Duplicate decision rejected -> 409
        dup_dec = client.post(
            f"/api/doctors/reviews/{review_id}/decision",
            headers=doc_headers,
            json={"decision": "reject", "clinical_notes": "Duplicate attempt"},
        )
        assert dup_dec.status_code == 409

        # Doctor review history populated
        assert len(client.get("/api/doctors/reviews/history", headers=doc_headers).json()) == 1

        # 4. Daily Monitoring & Notification Persistence + Safety + Preferences
        mon = client.post(
            "/api/monitoring/daily",
            headers=patient_headers,
            json={
                "log_date": "2026-12-17",
                "water_intake_ml": 2250,
                "activity_minutes": 35,
                "symptoms_notes": "Feeling energized",
                "planned_meals": [{"meal": "breakfast"}, {"meal": "lunch"}],
                "completed_meals": [{"meal": "breakfast"}],
            },
        )
        assert mon.status_code == 200
        assert mon.json()["meal_completion_rate"] == 0.5
        assert mon.json()["clinical_use_allowed"] is False

        # Reminder deduplication & medication-prescribing block
        rem1 = client.post(
            "/api/notifications",
            headers=patient_headers,
            json={
                "notification_type": "WATER_REMINDER",
                "title": "Drink Water",
                "message": "Time for your afternoon hydration check-in.",
                "dedup_key": "water-2026-12-17-pm",
            },
        )
        rem2 = client.post(
            "/api/notifications",
            headers=patient_headers,
            json={
                "notification_type": "WATER_REMINDER",
                "title": "Drink Water",
                "message": "Duplicate trigger",
                "dedup_key": "water-2026-12-17-pm",
            },
        )
        assert rem1.status_code == 200 and rem2.status_code == 200
        assert rem1.json()["id"] == rem2.json()["id"]
        assert "diabetes" not in rem1.json()["lock_screen_safe_summary"].lower()

        bad_med = client.post(
            "/api/notifications",
            headers=patient_headers,
            json={
                "notification_type": "FOLLOW_UP_REMINDER",
                "title": "Medication Schedule",
                "message": "Prescribe metformin dose 500mg at night.",
            },
        )
        assert bad_med.status_code == 422

        notif_id = rem1.json()["id"]
        # Cross-user notification access blocked
        assert client.patch(f"/api/notifications/{notif_id}/read", headers=doc_headers).status_code == 403
        assert client.patch(f"/api/notifications/{notif_id}/read", headers=patient_headers).json()["is_read"] is True

        # 5. Chatbot history & feedback persistence in PostgreSQL
        cs = client.post("/api/v1/chatbot/sessions", headers=patient_headers, json={"title": "Diet Q&A", "language": "english"})
        assert cs.status_code == 200
        cm = client.post("/api/v1/chatbot/sessions/sess-e2e-1/messages", headers=patient_headers, json={"message": "Is ragi safe?"})
        assert cm.status_code == 200
        hist = client.get("/api/v1/chatbot/sessions/history", headers=patient_headers)
        assert hist.status_code == 200
        assert hist.json()[0]["message_count"] == 2
        fb = client.post("/api/v1/chatbot/feedback", headers=patient_headers, json={"session_id": "sess-e2e-1", "message_id": "msg-a-1", "rating": "helpful"})
        assert fb.status_code == 200

        # Ensure all new ORM tables received rows cleanly
        assert db_session.query(FoodLog).count() >= 1
        assert db_session.query(FoodAnalysisRecord).count() == 1
        assert db_session.query(EducationalMealPlan).count() == 1
        assert db_session.query(MealPlanItem).count() >= 1
        assert db_session.query(DietaryMonitoringLog).count() == 1
        assert db_session.query(DoctorReviewRequest).count() == 1
        assert db_session.query(DoctorReviewDecision).count() == 1
        assert db_session.query(ChatSession).count() == 1
        assert db_session.query(ChatMessage).count() == 2
        assert db_session.query(Notification).count() >= 3
        assert db_session.query(FeedbackRecord).count() == 1
    finally:
        app.dependency_overrides.clear()
