import os
import sys
import unittest

from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "recommendation_engine"))

from current_food_analysis import analyze_current_food
from food_action_engine import (
    ACTION_BLOCK,
    ACTION_MODIFY,
    ACTION_REDUCE,
    ACTION_REPLACE,
    ACTION_RETAIN,
    evaluate_logged_food_actions,
)
from recommendation_api import create_recommendation_router


class Step35IntegrationTests(unittest.TestCase):
    def setUp(self):
        os.environ["ENABLE_RECOMMENDATION_RESEARCH"] = "true"
        os.environ["RECOMMENDATION_API_KEY"] = "step35-test-key"
        self.catalogue = [
            {
                "food_id": "F001",
                "food_name": "Steamed Idli",
                "nutrition_basis": "per_100g",
                "serving_size_g": 100,
                "serving_unit": "g",
                "energy_kcal": 140,
                "protein_g": 4,
                "carbohydrate_g": 24,
                "fat_g": 1,
                "fiber_g": 2,
                "sodium_mg": 120,
                "added_sugar_g": 0,
                "allergen_status": "ESTABLISHED",
                "allergens": "",
                "diet_type": "vegetarian",
                "cuisine_type": "Indian",
            },
            {
                "food_id": "F002",
                "food_name": "Deep Fried Savory",
                "nutrition_basis": "per_100g",
                "serving_size_g": 100,
                "serving_unit": "g",
                "energy_kcal": 300,
                "protein_g": 5,
                "carbohydrate_g": 20,
                "fat_g": 15,
                "saturated_fat_g": 4,
                "sodium_mg": 250,
                "allergen_status": "ESTABLISHED",
                "allergens": "",
                "diet_type": "vegetarian",
                "cuisine_type": "Indian",
            },
            {
                "food_id": "F003",
                "food_name": "White Rice",
                "nutrition_basis": "per_100g",
                "serving_size_g": 100,
                "serving_unit": "g",
                "energy_kcal": 180,
                "protein_g": 3,
                "carbohydrate_g": 45,
                "fat_g": 0.5,
                "sodium_mg": 10,
                "allergen_status": "ESTABLISHED",
                "allergens": "",
                "diet_type": "vegetarian",
                "cuisine_type": "Indian",
            },
            {
                "food_id": "F004",
                "food_name": "Salty Pickle Curry",
                "nutrition_basis": "per_100g",
                "serving_size_g": 100,
                "serving_unit": "g",
                "energy_kcal": 120,
                "protein_g": 1,
                "carbohydrate_g": 10,
                "fat_g": 8,
                "sodium_mg": 850,
                "allergen_status": "ESTABLISHED",
                "allergens": "",
                "diet_type": "vegetarian",
                "cuisine_type": "Indian",
            },
            {
                "food_id": "F005",
                "food_name": "Unverified Street Snack",
                "nutrition_basis": "per_100g",
                "serving_size_g": 100,
                "serving_unit": "g",
                "energy_kcal": 250,
                "protein_g": 4,
                "carbohydrate_g": 30,
                "fat_g": 10,
                "allergen_status": "NOT_ESTABLISHED",
                "allergens": "",
                "diet_type": "vegetarian",
                "cuisine_type": "Indian",
            },
        ]
        app = FastAPI()
        app.include_router(create_recommendation_router(self.catalogue))
        self.client = TestClient(app)

    def test_food_action_classifications_cover_all_five_categories(self):
        profile = {
            "patient_identifier": "step35-p1",
            "age": 48,
            "height_cm": 170,
            "weight_kg": 80,
            "diagnosed_conditions": ["Type 2 Diabetes", "Hypertension"],
            "allergies": ["peanuts"],
        }
        logs = [
            {"meal_date": "2026-12-17", "meal_type": "breakfast", "food_name": "Steamed Idli", "quantity": 100, "quantity_unit": "g"},
            {"meal_date": "2026-12-17", "meal_type": "snack", "food_name": "Deep Fried Savory", "quantity": 80, "quantity_unit": "g", "preparation_method": "deep fried"},
            {"meal_date": "2026-12-17", "meal_type": "lunch", "food_name": "Salty Pickle Curry", "quantity": 100, "quantity_unit": "g"},
            {"meal_date": "2026-12-17", "meal_type": "dinner", "food_name": "White Rice", "quantity": 100, "quantity_unit": "g"},
            {"meal_date": "2026-12-17", "meal_type": "snack", "food_name": "Unverified Street Snack", "quantity": 100, "quantity_unit": "g"},
        ]
        cfa = analyze_current_food(profile, logs, self.catalogue)
        res = evaluate_logged_food_actions(profile, cfa["analysed_foods"], self.catalogue)
        counts = res["action_counts"]
        self.assertEqual(counts[ACTION_RETAIN], 1)
        self.assertEqual(counts[ACTION_MODIFY], 1)
        self.assertEqual(counts[ACTION_REDUCE], 1)
        self.assertEqual(counts[ACTION_REPLACE], 1)
        self.assertEqual(counts[ACTION_BLOCK], 1)
        self.assertFalse(res["clinical_use_allowed"])

    def test_food_actions_complete_analysis_and_monitoring_endpoints(self):
        payload = {
            "profile": {
                "patient_identifier": "step35-api-p1",
                "age": 48,
                "height_cm": 170,
                "weight_kg": 80,
                "diagnosed_conditions": ["Type 2 Diabetes"],
                "allergies": ["peanuts"],
            },
            "food_logs": [
                {"meal_date": "2026-12-17", "meal_type": "breakfast", "food_name": "Steamed Idli", "quantity": 100, "quantity_unit": "g"},
            ],
        }
        headers = {"Authorization": "Bearer step35-test-key"}
        r_act = self.client.post("/recommendation/food-actions", headers=headers, json=payload)
        self.assertEqual(r_act.status_code, 200)
        self.assertFalse(r_act.json()["clinical_use_allowed"])
        self.assertIn("action_counts", r_act.json()["food_actions"])

        r_comp = self.client.post("/recommendation/complete-analysis", headers=headers, json=payload)
        self.assertEqual(r_comp.status_code, 200)
        body = r_comp.json()
        self.assertIn("food_actions", body)
        self.assertEqual(body["doctor_review_contract"]["approval_state"], "PENDING_DOCTOR_REVIEW")

        r_notif = self.client.post(
            "/recommendation/monitoring-notification?patient_id=step35-api-p1&language=tanglish",
            headers=headers,
            json={
                "planned_meals": [{"meal": "breakfast"}],
                "completed_meals": [{"meal": "breakfast"}],
            },
        )
        self.assertEqual(r_notif.status_code, 200)
        self.assertEqual(r_notif.json()["notification_type"], "DIETARY_MONITORING_SUMMARY")
        self.assertFalse(r_notif.json()["clinical_use_allowed"])
