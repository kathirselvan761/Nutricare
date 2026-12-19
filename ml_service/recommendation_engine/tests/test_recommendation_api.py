import os
import sys
import unittest

from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "recommendation_engine"))

from recommendation_api import create_recommendation_router


class RecommendationApiTests(unittest.TestCase):
    def setUp(self):
        os.environ["ENABLE_RECOMMENDATION_RESEARCH"] = "true"
        os.environ["RECOMMENDATION_API_KEY"] = "test-key"
        app = FastAPI()
        app.include_router(
            create_recommendation_router(
                [
                    {
                        "food_id": "F001",
                        "food_name": "Idli",
                        "food_aliases": [],
                        "serving_size_g": 80,
                        "serving_unit": "piece",
                        "nutrition_basis": "per_100g",
                        "energy_kcal": 160,
                        "protein_g": 5,
                        "carbohydrate_g": 30,
                        "fat_g": 2,
                        "fiber_g": 2,
                    }
                ]
            )
        )
        self.client = TestClient(app)

    def test_health_endpoint(self):
        response = self.client.get("/recommendation/health")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["clinical_use_allowed"])

    def test_analyze_food_with_auth(self):
        response = self.client.post(
            "/recommendation/analyze-food",
            headers={"Authorization": "Bearer test-key"},
            json={
                "profile": {
                    "patient_identifier": "synthetic-001",
                    "age": 45,
                    "height_cm": 170,
                    "weight_kg": 70,
                    "diagnosed_conditions": ["Type 2 Diabetes"],
                },
                "food_logs": [
                    {
                        "meal_date": "2026-12-17",
                        "meal_type": "breakfast",
                        "food_name": "Idli",
                        "quantity": 160,
                        "quantity_unit": "g",
                    }
                ],
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["current_food_analysis"]["daily_nutrient_summary"][
                "energy_kcal"
            ],
            256.0,
        )

    def test_authentication_required(self):
        response = self.client.post(
            "/recommendation/analyze-profile",
            json={
                "patient_identifier": "synthetic-001",
                "age": 45,
                "height_cm": 170,
                "weight_kg": 70,
                "diagnosed_conditions": ["Type 2 Diabetes"],
            },
        )
        self.assertEqual(response.status_code, 401)

    def test_complete_analysis_returns_executed_sections(self):
        response = self.client.post(
            "/recommendation/complete-analysis",
            headers={"Authorization": "Bearer test-key"},
            json={
                "profile": {
                    "patient_identifier": "synthetic-001",
                    "age": 45,
                    "height_cm": 170,
                    "weight_kg": 85,
                    "diagnosed_conditions": ["Type 2 Diabetes"],
                    "dietary_preferences": ["vegetarian"],
                },
                "food_logs": [
                    {
                        "meal_date": "2026-12-17",
                        "meal_type": "breakfast",
                        "food_name": "Idli",
                        "quantity": 160,
                        "quantity_unit": "g",
                    }
                ],
            },
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "PARTIAL_RESEARCH_RESULT")
        self.assertIn("recommendations", body)
        self.assertIn("daily_meal_plan", body)
        self.assertIn("explanation", body)

    def test_descriptive_adherence_endpoint(self):
        response = self.client.post(
            "/recommendation/adherence",
            headers={"Authorization": "Bearer test-key"},
            json={
                "planned_meals": [{"meal": "breakfast"}],
                "completed_meals": [{"meal": "breakfast"}],
                "replacements": [],
                "weight_history": [
                    {
                        "date": "2026-12-17",
                        "height_cm": 170,
                        "weight_kg": 85,
                    }
                ],
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["meal_plan_completion_rate"],
            1.0,
        )


if __name__ == "__main__":
    unittest.main()
