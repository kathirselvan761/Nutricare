import sys
import unittest
from pathlib import Path

ENGINE_DIR = Path(__file__).resolve().parents[1]
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

from verify_nutrition_database_step36 import run_step36_nutrition_verification


class Step36NutritionVerificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.report = run_step36_nutrition_verification(write_reports=False)

    def test_unified_counts_and_quarantine_intact(self) -> None:
        summary = self.report["database_summary"]
        self.assertEqual(summary["total_records"], 1512)
        self.assertEqual(summary["indb_records"], 1014)
        self.assertEqual(summary["usda_foundation_records"], 498)
        self.assertEqual(summary["quarantined_records_total"], 5109)
        self.assertEqual(
            self.report["indb_ingredient_audit"]["unresolved_unique_ingredient_codes"],
            140,
        )
        self.assertEqual(self.report["usda_nutrient_2066_audit"]["quarantined_rows"], 30)

    def test_safety_and_allergen_governance_fail_closed(self) -> None:
        allergen = self.report["allergen_governance"]
        prov = self.report["provenance_and_licensing"]
        self.assertEqual(allergen["unknown_allergen_status_count"], 1512)
        self.assertEqual(allergen["cross_contact_information_unavailable_count"], 1512)
        self.assertEqual(allergen["assumed_allergen_free_count"], 0)
        self.assertEqual(prov["nutrition_verified_true_count"], 0)
        self.assertEqual(prov["clinical_use_allowed_true_count"], 0)
        self.assertEqual(prov["source_license_distribution"], {"NOT_VERIFIED": 1512})

    def test_calculation_accuracy_and_identifier_uniqueness(self) -> None:
        ids = self.report["identifier_and_duplicate_audit"]
        calc = self.report["nutrient_unit_and_calculation_audit"]
        self.assertEqual(ids["duplicate_food_id_count"], 0)
        self.assertEqual(ids["duplicate_source_id_pair_count"], 0)
        self.assertEqual(calc["indb_raw_energy_kcal_mismatches"], 0)
        self.assertEqual(calc["indb_raw_sfa_mg_to_g_mismatches"], 0)
        self.assertEqual(calc["usda_per_serving_calculation_mismatches"], 0)


if __name__ == "__main__":
    unittest.main()
