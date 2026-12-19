import sys
import unittest

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "recommendation_engine"))

from meal_plan_generator import generate_daily_meal_plan
from weekly_meal_planner import generate_weekly_meal_plan


class MealPlanTests(unittest.TestCase):
    def setUp(self):
        self.catalogue = []
        for index, name in enumerate(
            ["Idli", "Sambar", "Rice", "Roti", "Curd"]
        ):
            self.catalogue.append(
                {
                    "food_id": f"TEST:{index}",
                    "food_name": name,
                    "aliases": "[]",
                    "nutrition_basis": "per_100g",
                    "allergen_status": "ESTABLISHED",
                    "allergens": "",
                    "cuisine_type": "Indian",
                    "diet_type": "vegetarian",
                    "research_eligibility": "ELIGIBLE_RESEARCH",
                    "source_reference": "Synthetic test fixture",
                }
            )
        self.profile = {
            "patient_identifier": "synthetic-001",
            "age": 45,
            "height_cm": 170,
            "weight_kg": 85,
            "diagnosed_conditions": ["Type 2 Diabetes"],
            "dietary_preferences": ["vegetarian"],
            "cuisine_preference": ["Indian"],
        }

    def test_daily_plan_returns_review_required(self):
        result = generate_daily_meal_plan(
            self.profile,
            [],
            self.catalogue,
        )
        self.assertEqual(result["status"], "REVIEW_REQUIRED")
        self.assertEqual(len(result["meals"]), 5)
        self.assertTrue(result["validation"]["valid"])

    def test_weekly_plan_returns_seven_days(self):
        result = generate_weekly_meal_plan(
            self.profile,
            [],
            self.catalogue,
        )
        self.assertEqual(result["status"], "REVIEW_REQUIRED")
        self.assertEqual(len(result["days"]), 7)


if __name__ == "__main__":
    unittest.main()
