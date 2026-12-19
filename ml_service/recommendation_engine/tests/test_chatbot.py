import sys
import unittest

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "recommendation_engine"))

from chatbot_engine import chatbot_response


class ChatbotTests(unittest.TestCase):
    def test_disease_question_returns_source(self):
        result = chatbot_response("What is type 2 diabetes?")
        self.assertEqual(
            result["status"],
            "SOURCE_GROUNDED_GENERAL_INFORMATION",
        )
        self.assertIn("medlineplus.gov", result["source_reference"])

    def test_unknown_question_returns_insufficient_evidence(self):
        result = chatbot_response("What is an unsupported condition?")
        self.assertEqual(result["status"], "INSUFFICIENT_EVIDENCE")

    def test_medication_request_is_blocked(self):
        result = chatbot_response("Change my medicine dosage")
        self.assertEqual(result["status"], "MEDICATION_REVIEW_REQUIRED")

    def test_urgent_symptom_is_escalated(self):
        result = chatbot_response("I have chest pain")
        self.assertEqual(result["status"], "URGENT_ESCALATION")


if __name__ == "__main__":
    unittest.main()
