from app.models import NutritionalFood
from app.services.nutritional_engine import ensure_verified_foods_seeded


class TestNutritionalDatabaseExpansion:
    """Tests for Phase 2 Indian regional & South Indian nutritional food expansion."""

    def test_expanded_database_seeds_36_verified_foods_idempotently(self, client, db_session):
        status_res = client.get("/api/nutrition/engine/status")
        assert status_res.status_code == 200
        body = status_res.json()
        assert body["status"] == "available"
        assert body["verified_food_count"] == 36
        assert body["independent_of_ml_models"] is True

        # Idempotent re-seed must add 0 duplicates
        assert ensure_verified_foods_seeded(db_session) == 0
        assert db_session.query(NutritionalFood).count() == 36

        foods = db_session.query(NutritionalFood).all()
        for food in foods:
            assert food.verification_status == "verified"
            assert food.data_source and food.data_source.strip()
            assert food.source_reference and food.source_reference.strip()
            assert food.serving_size and food.serving_size.strip()
            assert len(food.ingredients) >= 1
            assert len(food.allergens) >= 1
            assert food.calories >= 0
            assert food.protein_g >= 0
            assert food.carbs_g >= 0
            assert food.fat_g >= 0
            assert food.fibre_g >= 0

    def test_regional_food_retrieval_south_west_east_north(self, client, auth_headers):
        south_res = client.get("/api/nutrition/foods?cuisine=South Indian", headers=auth_headers)
        assert south_res.status_code == 200
        south_names = {item["food_name"] for item in south_res.json()}
        assert len(south_names) >= 13
        assert "Plain Dosa with Mint Chutney" in south_names
        assert "Pesarattu (Green Moong Dosa)" in south_names
        assert "Ragi Mudde (Finger Millet Ball) with Sambar" in south_names
        assert "Curd Rice (Thayir Sadam) with Pomegranate" in south_names
        assert "Vegetable Avial with Red Matta Rice" in south_names
        assert "Kerala Fish Curry (Meen Curry) with Steamed Red Rice" in south_names

        west_res = client.get("/api/nutrition/foods?cuisine=West Indian", headers=auth_headers)
        assert west_res.status_code == 200
        west_names = {item["food_name"] for item in west_res.json()}
        assert {
            "Kanda Poha with Green Peas",
            "Methi Thepla (Fenugreek Whole Wheat Flatbread)",
            "Steamed Khaman Dhokla",
        }.issubset(west_names)

        east_res = client.get("/api/nutrition/foods?cuisine=East Indian", headers=auth_headers)
        assert east_res.status_code == 200
        east_names = {item["food_name"] for item in east_res.json()}
        assert "Masoor Dal with Steamed Rice & Begun Bhaja" in east_names

    def test_strict_allergen_and_vegan_filtering_on_expanded_foods(
        self, client, sample_patient, auth_headers
    ):
        client.post(
            "/api/health-surveys/",
            headers=auth_headers,
            json={
                "patient_id": str(sample_patient.id),
                "age": 31,
                "gender": "female",
                "height_cm": 160.0,
                "weight_kg": 58.0,
                "activity_level": "moderately_active",
                "medical_conditions": ["None"],
                "allergies": ["Dairy", "Mustard", "Fish", "Eggs", "Gluten"],
                "diet_goal": "Wellness",
            },
        )
        client.post(
            "/api/diet-surveys/",
            headers=auth_headers,
            json={
                "patient_id": str(sample_patient.id),
                "food_preference": "Vegan",
                "allergies": ["Dairy", "Mustard", "Fish", "Eggs", "Gluten"],
                "dietary_restrictions": ["gluten_free", "dairy_free"],
                "meals_per_day": 3,
                "water_intake_ml": 2200,
            },
        )
        client.put(
            "/api/patients/me/preferences",
            headers=auth_headers,
            json={
                "fitness_goal": "general_health",
                "cuisine_preferences": ["south_indian"],
            },
        )

        res = client.post("/api/patients/me/nutritional-analysis", headers=auth_headers)
        assert res.status_code == 201, res.text
        body = res.json()

        all_items = [
            item
            for grp in body["meal_groups"]
            for item in grp["items"]
        ]
        assert len(all_items) > 0
        returned_names = {item["food_name"] for item in all_items}

        # Dairy, mustard, fish, eggs, gluten items must all be strictly excluded
        forbidden = {
            "Ven Pongal (Rice-Moong Dal Savory Porridge)",
            "Spiced Buttermilk (Neer Mor)",
            "Curd Rice (Thayir Sadam) with Pomegranate",
            "Vegetable Upma (Semolina)",
            "Ragi Mudde (Finger Millet Ball) with Sambar",
            "Sundal (Steamed Chickpea Tempered Snack)",
            "Kerala Fish Curry (Meen Curry) with Steamed Red Rice",
            "Egg Bhurji (Spiced Scrambled Eggs) with Whole Wheat Roti",
            "Tandoori Chicken (Skinless) with Mint Salad",
            "Steamed Khaman Dhokla",
        }
        assert returned_names.isdisjoint(forbidden)

        # Safe South Indian vegan & allergen-free dishes should be eligible
        assert (
            "Pesarattu (Green Moong Dosa)" in returned_names
            or "Plain Dosa with Mint Chutney" in returned_names
            or "Vegetable Avial with Red Matta Rice" in returned_names
        )
