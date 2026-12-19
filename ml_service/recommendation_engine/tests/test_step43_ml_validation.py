import sys
import unittest
from pathlib import Path

ENGINE_DIR = Path(__file__).resolve().parents[1]
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

from verify_ml_validation_step43 import run_step43_ml_validation


class Step43IndependentMLValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.report = run_step43_ml_validation(write_reports=False)

    def test_model_hashes_preserved_and_matches_optimized(self) -> None:
        integ = self.report["artifact_integrity"]
        self.assertTrue(integ["deployment_vs_optimized_hashes_match"])
        self.assertTrue(integ["hashes_unchanged_after_validation"])
        self.assertFalse(integ["model_retraining"])

    def test_user_disjointness_and_no_false_fresh_holdout_claim(self) -> None:
        holdout = self.report["holdout_independence_assessment"]
        self.assertFalse(holdout["fresh_independent_holdout_exists"])
        self.assertTrue(holdout["user_level_separation_verified"])
        for split in holdout["splits"].values():
            self.assertEqual(split["user_overlap_train_val"], 0)
            self.assertEqual(split["user_overlap_train_test"], 0)
            self.assertEqual(split["user_overlap_val_test"], 0)

    def test_unresolved_formulas_and_safety_locks_intact(self) -> None:
        self.assertEqual(self.report["unresolved_upstream_formulas"]["unresolved_count"], 8)
        self.assertTrue(self.report["models"]["model3_health"]["retained_health_trend_feature_present"])
        self.assertFalse(self.report["safety_governance"]["live_ml_predictions_allowed"])
        self.assertFalse(self.report["safety_governance"]["clinical_use_allowed"])
        self.assertFalse(self.report["models"]["model1_food"]["probability_calibrated"])
        self.assertFalse(self.report["models"]["model3_health"]["probability_calibrated"])


if __name__ == "__main__":
    unittest.main()
