import sys
import unittest

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "recommendation_engine"))

from food_recommendation import recommend_foods


class FoodRecommendationTests(unittest.TestCase):
    def test_research_recommendation_is_review_required(self):
        catalogue = [
            {
                "food_id": "TEST:001",
                "food_name": "Idli",
                "aliases": "[]",
                "serving_size_g": 80,
                "serving_unit": "piece",
                "nutrition_basis": "per_100g",
                "energy_kcal": 160,
                "protein_g": 5,
                "carbohydrate_g": 30,
                "fat_g": 2,
                "fiber_g": 2,
                "allergen_status": "ESTABLISHED",
                "allergens": "",
                "cuisine_type": "Indian",
                "diet_type": "vegetarian",
                "research_eligibility": "ELIGIBLE_RESEARCH",
                "source_reference": "Synthetic test fixture",
            }
        ]
        result = recommend_foods(
            {
                "patient_identifier": "synthetic-001",
                "age": 45,
                "height_cm": 170,
                "weight_kg": 85,
                "diagnosed_conditions": ["Type 2 Diabetes"],
                "dietary_preferences": ["vegetarian"],
                "cuisine_preference": ["Indian"],
            },
            [
                {
                    "meal_date": "2026-12-17",
                    "meal_type": "breakfast",
                    "food_name": "Idli",
                    "quantity": 160,
                    "quantity_unit": "g",
                }
            ],
            catalogue,
        )
        self.assertEqual(result["status"], "REVIEW_REQUIRED")
        self.assertFalse(result["clinical_use_allowed"])
        self.assertEqual(
            result["recommendations"][0]["rule_evaluation"][
                "evidence_status"
            ],
            "SYNTHETIC_TEST_RULE",
        )

    def test_unknown_allergen_is_blocked(self):
        catalogue = [
            {
                "food_id": "TEST:002",
                "food_name": "Unknown allergen food",
                "aliases": "[]",
                "nutrition_basis": "per_100g",
                "allergen_status": "NOT_ESTABLISHED",
                "allergens": "",
                "research_eligibility": "ELIGIBLE_RESEARCH",
            }
        ]
        result = recommend_foods(
            {
                "patient_identifier": "synthetic-002",
                "age": 45,
                "height_cm": 170,
                "weight_kg": 85,
                "diagnosed_conditions": ["Hypertension"],
            },
            [],
            catalogue,
        )
        self.assertEqual(result["status"], "INSUFFICIENT_EVIDENCE")
        self.assertEqual(result["blocked_candidates"][0]["status"], "BLOCKED")


if __name__ == "__main__":
    unittest.main()
