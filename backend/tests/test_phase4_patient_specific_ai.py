from uuid import UUID

from app.models import NutritionalFood
from app.services import nutritional_engine


def _reg_patient(client, email: str, name: str = "Phase Four Patient") -> tuple[str, dict[str, str]]:
    res = client.post(
        "/api/auth/register",
        json={
            "full_name": name,
            "email": email,
            "password": "PatPass12!",
            "phone_number": "+919876543210",
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    return body["patient_id"], {"Authorization": f"Bearer {body['access_token']}"}


def _setup_surveys(
    client,
    pid: str,
    hdr: dict[str, str],
    health: dict | None,
    diet: dict | None,
    prefs: dict | None,
):
    if health is not None:
        r = client.post("/api/health-surveys/", headers=hdr, json={"patient_id": pid, **health})
        assert r.status_code in (200, 201), r.text
    if diet is not None:
        r = client.post("/api/diet-surveys/", headers=hdr, json={"patient_id": pid, **diet})
        assert r.status_code in (200, 201), r.text
    if prefs is not None:
        r = client.put("/api/patients/me/preferences", headers=hdr, json=prefs)
        assert r.status_code == 200, r.text


class TestPhase4PatientSpecificAI:
    """Comprehensive Phase 4 tests for all 16 patient profiles, safety, meal groups, and errors."""

    def test_all_16_patient_profiles_and_data_retrieval(self, client):
        profiles = [
            (
                "p01_healthy_veg",
                {"age": 28, "gender": "female", "height_cm": 162.0, "weight_kg": 58.0, "activity_level": "moderately_active", "diagnosed_conditions": ["None"]},
                {"food_preference": "Vegetarian", "allergies": ["None"], "dietary_restrictions": []},
                {"fitness_goal": "general_health", "cuisine_preferences": ["north_indian"]},
            ),
            (
                "p02_healthy_nonveg",
                {"age": 30, "gender": "male", "height_cm": 175.0, "weight_kg": 72.0, "activity_level": "very_active", "diagnosed_conditions": ["None"]},
                {"food_preference": "Non-Vegetarian", "allergies": ["None"], "dietary_restrictions": []},
                {"fitness_goal": "gain_muscle", "cuisine_preferences": ["pan_indian"]},
            ),
            (
                "p03_diabetes",
                {"age": 48, "gender": "male", "height_cm": 170.0, "weight_kg": 78.0, "activity_level": "lightly_active", "diagnosed_conditions": ["Type 2 Diabetes"]},
                {"food_preference": "Vegetarian", "allergies": ["None"], "dietary_restrictions": ["low_sugar"]},
                {"fitness_goal": "manage_condition", "cuisine_preferences": ["north_indian"]},
            ),
            (
                "p04_hypertension",
                {"age": 52, "gender": "female", "height_cm": 158.0, "weight_kg": 68.0, "activity_level": "lightly_active", "diagnosed_conditions": ["Hypertension"]},
                {"food_preference": "Vegetarian", "allergies": ["None"], "dietary_restrictions": ["low_sodium"]},
                {"fitness_goal": "manage_condition", "cuisine_preferences": ["south_indian"]},
            ),
            (
                "p05_obesity_weight_loss",
                {"age": 38, "gender": "female", "height_cm": 160.0, "weight_kg": 88.0, "activity_level": "sedentary", "diagnosed_conditions": ["Obesity"]},
                {"food_preference": "Vegetarian", "allergies": ["None"], "dietary_restrictions": []},
                {"fitness_goal": "lose_weight", "cuisine_preferences": ["north_indian"]},
            ),
            (
                "p06_peanut_allergy",
                {"age": 25, "gender": "male", "height_cm": 172.0, "weight_kg": 68.0, "activity_level": "moderately_active", "diagnosed_conditions": ["None"]},
                {"food_preference": "Vegetarian", "allergies": ["Peanuts"], "dietary_restrictions": []},
                {"fitness_goal": "general_health", "cuisine_preferences": ["pan_indian"]},
            ),
            (
                "p07_dairy_allergy",
                {"age": 29, "gender": "female", "height_cm": 164.0, "weight_kg": 59.0, "activity_level": "moderately_active", "diagnosed_conditions": ["None"]},
                {"food_preference": "Vegetarian", "allergies": ["Dairy"], "dietary_restrictions": ["dairy_free"]},
                {"fitness_goal": "general_health", "cuisine_preferences": ["south_indian"]},
            ),
            (
                "p08_gluten_intolerance",
                {"age": 33, "gender": "female", "height_cm": 165.0, "weight_kg": 60.0, "activity_level": "lightly_active", "diagnosed_conditions": ["None"]},
                {"food_preference": "Vegetarian", "allergies": ["Gluten"], "dietary_restrictions": ["gluten_free"]},
                {"fitness_goal": "maintain", "cuisine_preferences": ["south_indian"]},
            ),
            (
                "p09_multi_allergy",
                {"age": 31, "gender": "male", "height_cm": 174.0, "weight_kg": 70.0, "activity_level": "moderately_active", "diagnosed_conditions": ["None"]},
                {"food_preference": "Non-Vegetarian", "allergies": ["Peanuts", "Dairy", "Gluten"], "dietary_restrictions": ["dairy_free", "gluten_free"]},
                {"fitness_goal": "general_health", "cuisine_preferences": ["south_indian"]},
            ),
            (
                "p10_veg_diabetes",
                {"age": 54, "gender": "female", "height_cm": 156.0, "weight_kg": 66.0, "activity_level": "lightly_active", "diagnosed_conditions": ["Type 2 Diabetes"]},
                {"food_preference": "Vegetarian", "allergies": ["None"], "dietary_restrictions": ["low_sugar"]},
                {"fitness_goal": "manage_condition", "cuisine_preferences": ["south_indian"]},
            ),
            (
                "p11_veg_peanut_weight_loss",
                {"age": 36, "gender": "female", "height_cm": 162.0, "weight_kg": 76.0, "activity_level": "lightly_active", "diagnosed_conditions": ["None"]},
                {"food_preference": "Vegetarian", "allergies": ["Peanuts"], "dietary_restrictions": []},
                {"fitness_goal": "lose_weight", "cuisine_preferences": ["north_indian"]},
            ),
            (
                "p12_south_indian_pref",
                {"age": 27, "gender": "male", "height_cm": 176.0, "weight_kg": 71.0, "activity_level": "moderately_active", "diagnosed_conditions": ["None"]},
                {"food_preference": "Vegetarian", "allergies": ["None"], "dietary_restrictions": []},
                {"fitness_goal": "general_health", "cuisine_preferences": ["south_indian"]},
            ),
            (
                "p13_north_indian_pref",
                {"age": 27, "gender": "female", "height_cm": 163.0, "weight_kg": 57.0, "activity_level": "moderately_active", "diagnosed_conditions": ["None"]},
                {"food_preference": "Vegetarian", "allergies": ["None"], "dietary_restrictions": []},
                {"fitness_goal": "general_health", "cuisine_preferences": ["north_indian"]},
            ),
            (
                "p14_incomplete_health",
                None,
                {"food_preference": "Vegetarian", "allergies": ["None"], "dietary_restrictions": []},
                {"fitness_goal": "general_health", "cuisine_preferences": ["south_indian"]},
            ),
            (
                "p15_missing_prefs",
                {"age": 41, "gender": "male", "height_cm": 171.0, "weight_kg": 73.0, "activity_level": "lightly_active", "diagnosed_conditions": ["None"]},
                {"food_preference": "Vegetarian", "allergies": ["None"], "dietary_restrictions": []},
                None,
            ),
            (
                "p16_multi_conditions",
                {"age": 58, "gender": "male", "height_cm": 169.0, "weight_kg": 89.0, "activity_level": "sedentary", "diagnosed_conditions": ["Type 2 Diabetes", "Hypertension", "Obesity"]},
                {"food_preference": "Vegetarian", "allergies": ["None"], "dietary_restrictions": ["low_sodium", "low_sugar"]},
                {"fitness_goal": "lose_weight", "cuisine_preferences": ["south_indian"]},
            ),
        ]

        for idx, (tag, health, diet, prefs) in enumerate(profiles):
            alpha = chr(ord("A") + idx)
            pid, hdr = _reg_patient(client, f"{tag}@example.com", f"Patient Profile {alpha}")
            _setup_surveys(client, pid, hdr, health, diet, prefs)
            res = client.post("/api/patients/me/nutritional-analysis", headers=hdr)
            assert res.status_code == 201, f"{tag}: {res.text}"
            body = res.json()

            # All 5 meal categories must be present
            cats = [g["meal_category"] for g in body["meal_groups"]]
            assert cats == ["Breakfast", "Morning Snack", "Lunch", "Evening Snack", "Dinner"]

            # No duplicate food codes within any meal category
            for g in body["meal_groups"]:
                codes = [it["food_code"] for it in g["items"]]
                assert len(codes) == len(set(codes))

            # Medical condition profiles must require professional review
            if health and any(c != "None" for c in health.get("diagnosed_conditions", [])):
                assert body["overall_review_status"] == "requires_professional_review"

            # Incomplete health survey must not invent age/bmi
            if tag == "p14_incomplete_health":
                assert body["data_completeness"] == "partial"
                assert "health_survey" in body["missing_fields"]
                assert body["patient_summary"]["age"] == "unknown"
                assert body["patient_summary"]["bmi"] == "unknown"

            # Missing prefs must report missing fitness_goal
            if tag == "p15_missing_prefs":
                assert body["data_completeness"] == "partial"
                assert "fitness_goal" in body["missing_fields"]

            # Obesity BMI check
            if tag == "p05_obesity_weight_loss":
                assert body["bmi"] is not None and body["bmi"] > 30.0

    def test_missing_food_allergen_metadata_is_never_assumed_safe(self, db_session):
        incomplete_food = NutritionalFood(
            food_code="TEST-MISSING-META",
            food_name="Unverified Test Dish",
            food_category="Test",
            meal_categories=["Breakfast"],
            cuisine="Pan-Indian",
            serving_size="100 g",
            calories=150.0,
            protein_g=5.0,
            carbs_g=20.0,
            fat_g=4.0,
            fibre_g=2.0,
            ingredients=[],
            allergens=[],
            dietary_category="Vegan",
            restrictions_supported=["vegan"],
            data_source="Test",
            source_reference="Test",
            verification_status="verified",
        )
        ok, reason = nutritional_engine._evaluate_food_eligibility(
            food=incomplete_food,
            diet_pref_lower="vegan",
            patient_allergens=set(),
            patient_restrictions=set(),
        )
        assert ok is False
        assert reason == "Missing ingredient or allergen metadata"

    def test_empty_food_database_and_error_handling(self, client, db_session, monkeypatch):
        pid, hdr = _reg_patient(client, "p4_err@example.com", "Phase Four Error")

        # GET before POST -> 404
        assert client.get("/api/patients/me/nutritional-analysis", headers=hdr).status_code == 404

        # Invalid patient UUID on doctor route -> 401/403/422
        assert client.get("/api/doctors/patients/not-a-uuid/nutritional-analysis", headers=hdr).status_code in (403, 422)

        # Empty food database -> 201 with empty_message in all 5 groups
        db_session.query(NutritionalFood).delete()
        db_session.commit()
        monkeypatch.setattr(nutritional_engine, "ensure_verified_foods_seeded", lambda db: 0)
        monkeypatch.setattr("app.routers.nutrition.ensure_verified_foods_seeded", lambda db: 0)

        res = client.post("/api/patients/me/nutritional-analysis", headers=hdr)
        assert res.status_code == 201
        body = res.json()
        assert len(body["meal_groups"]) == 5
        for grp in body["meal_groups"]:
            assert grp["items"] == []
            assert grp["empty_message"] is not None
