import sys
import unittest

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "recommendation_engine"))

from patient_profile import PatientProfileError, process_patient_profile


class PatientProfileTests(unittest.TestCase):
    def test_valid_profile_calculates_bmi(self):
        result = process_patient_profile(
            {
                "patient_identifier": "synthetic-001",
                "age": 45,
                "height_cm": 170,
                "weight_kg": 70,
                "diagnosed_conditions": ["Type 2 Diabetes"],
            }
        )
        self.assertEqual(result["bmi"]["value"], 24.22)
        self.assertTrue(result["review_required"])

    def test_invalid_height_is_rejected(self):
        with self.assertRaises(PatientProfileError):
            process_patient_profile(
                {
                    "patient_identifier": "synthetic-002",
                    "age": 45,
                    "height_cm": 0,
                    "weight_kg": 70,
                    "diagnosed_conditions": ["Hypertension"],
                }
            )

    def test_missing_diagnosed_conditions_is_rejected(self):
        with self.assertRaises(PatientProfileError):
            process_patient_profile(
                {
                    "patient_identifier": "synthetic-003",
                    "age": 45,
                    "height_cm": 170,
                    "weight_kg": 70,
                    "diagnosed_conditions": [],
                }
            )


if __name__ == "__main__":
    unittest.main()
