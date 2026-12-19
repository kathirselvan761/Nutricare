import sys
import unittest

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "recommendation_engine"))

from disease_explanation import explain_disease
from disease_rule_engine import DiseaseRuleEngine
from explanation_engine import explain_complete


class ExplanationTests(unittest.TestCase):
    def test_disease_explanation_is_source_grounded(self):
        result = explain_disease("Type 2 Diabetes")
        self.assertEqual(result["status"], "GENERAL_INFORMATION")
        self.assertIn("medlineplus.gov", result["source_reference"])
        self.assertFalse(result["clinical_use_allowed"])

    def test_canonical_underscored_disease_ids_resolve_cleanly(self):
        engine = DiseaseRuleEngine()
        for disease_id in (
            "type2_diabetes",
            "high_cholesterol",
            "cardiovascular_disease",
            "chronic_kidney_disease",
        ):
            explained = explain_disease(disease_id)
            self.assertEqual(explained["status"], "GENERAL_INFORMATION")
            self.assertEqual(explained["disease_id"], disease_id)
            self.assertFalse(explained["clinical_use_allowed"])
            self.assertEqual(engine.resolve_disease_ids([disease_id]), [disease_id])

    def test_unknown_disease_returns_insufficient_evidence(self):
        result = explain_disease("Unsupported Disease")
        self.assertEqual(result["status"], "INSUFFICIENT_EVIDENCE")

    def test_complete_explanation_separates_uncertainty(self):
        result = explain_complete(
            {
                "diagnosed_conditions": ["Hypertension"],
            }
        )
        self.assertEqual(result["status"], "RESEARCH_EXPLANATION")
        self.assertIn("No individual", result["patient_specific_observations"])
        self.assertFalse(result["clinical_use_allowed"])


if __name__ == "__main__":
    unittest.main()
