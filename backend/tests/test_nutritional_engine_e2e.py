import uuid

from app.dependencies import hash_password
from app.models import NutritionalFood, User


def _seed_admin(client, db_session, email: str = "e2e_admin@nutricare.ai") -> dict:
    admin = User(
        full_name="E2E Admin",
        email=email,
        password_hash=hash_password("AdminPass12!"),
        role="admin",
        is_active=True,
    )
    db_session.add(admin)
    db_session.commit()
    res = client.post("/api/admin/login", json={"email": email, "password": "AdminPass12!"})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


class TestCompleteEndToEndAndNutritionalEngine:
    def test_complete_three_role_nutritional_engine_and_recommendation_workflow(
        self, client, db_session
    ):
        admin_headers = _seed_admin(client, db_session)

        # TEST 1: Patient registers and logs in
        p_reg = client.post(
            "/api/auth/register",
            json={
                "full_name": "Ananya Rao",
                "email": "ananya@gmail.com",
                "password": "PatPass12!",
            },
        )
        assert p_reg.status_code == 200
        patient_id = p_reg.json()["patient_id"]
        p_headers = {"Authorization": f"Bearer {p_reg.json()['access_token']}"}

        # TEST 2: Doctor registers and remains pending; another doctor is rejected with reason
        d1_reg = client.post(
            "/api/doctors/register",
            json={
                "full_name": "Dr. Asha Menon",
                "email": "asha@clinic.com",
                "password": "DocPass12!",
                "qualification": "MD Clinical Nutrition",
                "specialization": "Clinical Dietetics",
                "license_number": "LIC-E2E-101",
            },
        )
        assert d1_reg.status_code == 200
        doc1_id = d1_reg.json()["doctor_id"]
        pending_headers = {"Authorization": f"Bearer {d1_reg.json()['access_token']}"}
        assert client.get("/api/doctors/patients", headers=pending_headers).status_code == 403

        d2_reg = client.post(
            "/api/doctors/register",
            json={
                "full_name": "Dr. Rejected",
                "email": "rejected@clinic.com",
                "password": "DocPass12!",
                "qualification": "MBBS",
                "specialization": "General",
                "license_number": "LIC-E2E-102",
            },
        )
        assert d2_reg.status_code == 200
        doc2_id = d2_reg.json()["doctor_id"]

        rej_res = client.post(
            f"/api/admin/doctors/{doc2_id}/reject",
            json={"reason": "Invalid license documentation"},
            headers=admin_headers,
        )
        assert rej_res.status_code == 200
        assert rej_res.json()["doctor"]["verification_status"] == "rejected"
        assert rej_res.json()["doctor"]["rejection_reason"] == "Invalid license documentation"
        rej_login = client.post(
            "/api/doctors/login",
            json={"email": "rejected@clinic.com", "password": "DocPass12!"},
        )
        assert rej_login.status_code == 403
        assert "Invalid license documentation" in rej_login.json()["detail"]

        # TEST 3 & 4: Admin approves Doctor 1 & assigns Patient
        assert (
            client.post(f"/api/admin/doctors/{doc1_id}/approve", headers=admin_headers).status_code
            == 200
        )
        d1_login = client.post(
            "/api/doctors/login",
            json={"email": "asha@clinic.com", "password": "DocPass12!"},
        )
        assert d1_login.status_code == 200
        d1_headers = {"Authorization": f"Bearer {d1_login.json()['access_token']}"}

        # Unassigned doctor cannot run nutritional analysis
        assert (
            client.post(
                f"/api/doctors/patients/{patient_id}/nutritional-analysis",
                headers=d1_headers,
            ).status_code
            == 403
        )

        assert (
            client.post(
                f"/api/admin/patients/{patient_id}/assign-doctor",
                json={"doctor_id": doc1_id},
                headers=admin_headers,
            ).status_code
            == 200
        )

        # TEST 5 & 6: Patient completes Health Survey, Diet Survey (Vegetarian + tree_nuts allergy + low_sodium), and Preferences
        assert (
            client.post(
                "/api/health-surveys/",
                json={
                    "age": 32,
                    "gender": "Female",
                    "height_cm": 160.0,
                    "weight_kg": 64.0,
                    "diagnosed_conditions": ["None"],
                    "activity_level": "Moderately Active",
                },
                headers=p_headers,
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/api/diet-surveys/",
                json={
                    "food_preference": "Vegetarian",
                    "allergies": ["Tree Nuts"],
                    "dietary_restrictions": ["Low-sodium"],
                    "meals_per_day": 4,
                    "water_intake_ml": 2500,
                },
                headers=p_headers,
            ).status_code
            == 200
        )
        assert (
            client.put(
                "/api/patients/me/preferences",
                json={
                    "fitness_goal": "Weight Loss",
                    "cuisine_preferences": ["north_indian", "south_indian"],
                },
                headers=p_headers,
            ).status_code
            == 200
        )

        # Add an unverified/missing-allergen food item -> must NEVER appear in suggestions
        db_session.add(
            NutritionalFood(
                food_code="UNSAFE-001",
                food_name="Mystery Unlabeled Dish",
                food_category="Unknown",
                meal_categories=["Lunch"],
                cuisine="Pan-Indian",
                serving_size="1 plate",
                calories=200.0,
                protein_g=10.0,
                carbs_g=20.0,
                fat_g=5.0,
                fibre_g=3.0,
                ingredients=[],
                allergens=[],
                dietary_category="Vegan",
                restrictions_supported=["low_sodium"],
                data_source="Unverified",
                source_reference="None",
                verification_status="verified",
            )
        )
        db_session.commit()

        # TEST 7, 8, 9: Doctor runs Nutritional Recommendation Engine
        nutri_res = client.post(
            f"/api/doctors/patients/{patient_id}/nutritional-analysis",
            headers=d1_headers,
        )
        assert nutri_res.status_code == 201
        analysis = nutri_res.json()
        assert analysis["data_completeness"] == "complete"
        assert analysis["bmi"] == 25.0
        assert analysis["overall_review_status"] == "suitable_based_on_available_data"

        all_suggested_names = [
            item["food_name"]
            for grp in analysis["meal_groups"]
            for item in grp["items"]
        ]
        assert len(all_suggested_names) > 0
        # Tree nuts (almonds), non-veg (chicken/fish/egg), and unlabeled food must be strictly excluded!
        assert "Unsalted Soaked Almonds" not in all_suggested_names
        assert "Steamed Skinless Chicken Breast with Millet Roti" not in all_suggested_names
        assert "Grilled Rohu Fish with Steamed Vegetables & Rice" not in all_suggested_names
        assert "Mystery Unlabeled Dish" not in all_suggested_names

        # Pick first Breakfast item and verify explanation + data_source
        breakfast_items = next(
            g["items"] for g in analysis["meal_groups"] if g["meal_category"] == "Breakfast"
        )
        assert len(breakfast_items) >= 1
        chosen = breakfast_items[0]
        assert chosen["data_source"]
        assert "Suggested because" in chosen["explanation"]

        # TEST 10 & 11: Doctor creates draft referencing source_analysis_id and submits
        rec_create = client.post(
            f"/api/doctors/patients/{patient_id}/recommendations",
            json={
                "title": "Doctor-Authored Weight Management Plan",
                "summary": "Balanced high-fibre vegetarian meals.",
                "dietary_objective": "Weight Loss",
                "source_analysis_id": analysis["analysis_id"],
                "meals": [
                    {
                        "meal_type": "Breakfast",
                        "meal_time": "08:00 AM",
                        "food_name": chosen["food_name"],
                        "quantity": 1.0,
                        "unit": chosen["serving_size"],
                    }
                ],
            },
            headers=d1_headers,
        )
        assert rec_create.status_code == 201
        rec_id = rec_create.json()["id"]
        assert rec_create.json()["source_analysis_id"] == analysis["analysis_id"]

        # Patient cannot see draft
        assert client.get("/api/patients/me/recommendations", headers=p_headers).json() == []

        assert (
            client.post(
                f"/api/doctors/patients/{patient_id}/recommendations/{rec_id}/submit",
                headers=d1_headers,
            ).status_code
            == 200
        )

        # TEST 12: Patient receives notification and views submitted recommendation
        notifs = client.get("/api/notifications", headers=p_headers).json()["notifications"]
        assert any(n["title"] == "New Dietary Recommendation" for n in notifs)
        p_recs = client.get("/api/patients/me/recommendations", headers=p_headers).json()
        assert len(p_recs) == 1
        assert p_recs[0]["title"] == "Doctor-Authored Weight Management Plan"

        # Admin monitoring & status endpoints
        assert client.get("/api/admin/doctors", headers=admin_headers).status_code == 200
        act = client.get("/api/admin/recommendations/activity", headers=admin_headers)
        assert act.status_code == 200
        assert act.json()["submitted_count"] == 1
        assert act.json()["total_nutritional_analyses"] == 1

        eng = client.get("/api/nutrition/engine/status")
        assert eng.status_code == 200
        assert eng.json()["verified_food_count"] >= 18
        assert eng.json()["independent_of_ml_models"] is True

        # Security: Admin & Doctor cannot access patient-only endpoints
        assert client.get("/api/patients/me/nutritional-analysis", headers=admin_headers).status_code == 403
        assert client.get("/api/patients/me/nutritional-analysis", headers=d1_headers).status_code == 403

    def test_nutritional_engine_handles_missing_surveys_without_fabricating(self, client):
        p_reg = client.post(
            "/api/auth/register",
            json={
                "full_name": "Incomplete Patient",
                "email": "incomplete@gmail.com",
                "password": "PatPass12!",
            },
        )
        assert p_reg.status_code == 200
        p_headers = {"Authorization": f"Bearer {p_reg.json()['access_token']}"}

        res = client.post("/api/patients/me/nutritional-analysis", headers=p_headers)
        assert res.status_code == 201
        body = res.json()
        assert body["data_completeness"] == "insufficient"
        assert body["bmi"] is None
        assert "health_survey" in body["missing_fields"]
        assert "diet_survey" in body["missing_fields"]
        assert body["overall_review_status"] == "insufficient_information"
