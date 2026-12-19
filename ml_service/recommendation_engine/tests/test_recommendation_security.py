import sys
import unittest

from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "deployment"))

from security import RecommendationSecurityMiddleware


class RecommendationSecurityTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()

        @app.post("/recommendation/analyze")
        def analyze():
            return {"status": "OK"}

        app.add_middleware(
            RecommendationSecurityMiddleware,
            research_enabled=True,
            api_key="recommendation-test-key-32-characters",
            rate_limit_requests=5,
            rate_limit_window=60,
            max_concurrent=2,
        )
        self.client = TestClient(app)

    def test_missing_recommendation_key_is_rejected(self):
        response = self.client.post(
            "/recommendation/analyze",
            json={},
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.json()["detail"],
            "Recommendation API key required",
        )

    def test_invalid_recommendation_key_is_rejected(self):
        response = self.client.post(
            "/recommendation/analyze",
            headers={"Authorization": "Bearer invalid"},
            json={},
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.json()["detail"],
            "Invalid recommendation API key",
        )

    def test_valid_recommendation_key_is_accepted(self):
        response = self.client.post(
            "/recommendation/analyze",
            headers={
                "Authorization": (
                    "Bearer recommendation-test-key-32-characters"
                )
            },
            json={},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "OK")

    def test_recommendation_rate_limit_is_enforced(self):
        headers = {
            "Authorization": (
                "Bearer recommendation-test-key-32-characters"
            )
        }
        for _ in range(5):
            response = self.client.post(
                "/recommendation/analyze",
                headers=headers,
                json={},
            )
            self.assertEqual(response.status_code, 200)

        response = self.client.post(
            "/recommendation/analyze",
            headers=headers,
            json={},
        )
        self.assertEqual(response.status_code, 429)
        self.assertIn("Retry-After", response.headers)


if __name__ == "__main__":
    unittest.main()
