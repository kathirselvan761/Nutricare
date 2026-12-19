import sys
import unittest

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "recommendation_engine"))

from current_food_analysis import analyze_current_food


class CurrentFoodAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.catalogue = [
            {
                "food_id": "F001",
                "food_name": "Idli",
                "food_aliases": ["Rice Cake"],
                "serving_size_g": 80,
                "serving_unit": "piece",
                "nutrition_basis": "per_100g",
                "energy_kcal": 160,
                "protein_g": 5,
                "carbohydrate_g": 30,
                "fat_g": 2,
                "fiber_g": 2,
                "nutrition_source": "Synthetic test fixture",
                "source_reference": "Synthetic test fixture",
            }
        ]

    def test_exact_match_and_nutrient_calculation(self):
        result = analyze_current_food(
            {
                "diagnosed_conditions": ["Type 2 Diabetes"],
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
            self.catalogue,
        )
        self.assertEqual(
            result["daily_nutrient_summary"]["energy_kcal"],
            256.0,
        )
        self.assertFalse(result["review_required"])

    def test_fuzzy_match_is_not_auto_accepted(self):
        result = analyze_current_food(
            {
                "diagnosed_conditions": ["Type 2 Diabetes"],
            },
            [
                {
                    "meal_date": "2026-12-17",
                    "meal_type": "breakfast",
                    "food_name": "Idlli",
                    "quantity": 1,
                    "quantity_unit": "serving",
                }
            ],
            self.catalogue,
        )
        self.assertEqual(result["ambiguous_foods"][0]["match_status"], "AMBIGUOUS")
        self.assertTrue(result["review_required"])


if __name__ == "__main__":
    unittest.main()
