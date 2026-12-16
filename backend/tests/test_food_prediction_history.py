from datetime import datetime, timedelta, timezone
from uuid import UUID

from app.models import AiPrediction


def _create_patient_with_headers(client, email: str) -> tuple[UUID, dict[str, str]]:
    res = client.post(
        "/api/auth/register",
        json={
            "full_name": "History Test Patient",
            "email": email,
            "password": "Pass1234!",
            "phone_number": "+919876543210",
        },
    )
    assert res.status_code in (200, 201)
    body = res.json()
    return UUID(body["patient_id"]), {"Authorization": f"Bearer {body['access_token']}"}


class TestFoodPredictionHistory:
    """Tests for GET /api/ai/research/predictions."""

    def test_empty_history_and_unauthorized_and_invalid_pagination(
        self, client, sample_patient, auth_headers
    ):
        # Unauthorized -> 401
        assert client.get("/api/ai/research/predictions").status_code == 401

        # Empty history -> 200 with items=[]
        empty_res = client.get("/api/ai/research/predictions", headers=auth_headers)
        assert empty_res.status_code == 200
        body = empty_res.json()
        assert body["items"] == []
        assert body["total"] == 0
        assert body["has_more"] is False
        assert body["research_only"] is True

        # Invalid pagination -> 422
        assert client.get("/api/ai/research/predictions?limit=0", headers=auth_headers).status_code == 422
        assert client.get("/api/ai/research/predictions?limit=101", headers=auth_headers).status_code == 422
        assert client.get("/api/ai/research/predictions?offset=-1", headers=auth_headers).status_code == 422

    def test_history_filtering_ordering_pagination_and_isolation(
        self, client, db_session, sample_patient, auth_headers
    ):
        other_patient_id, other_headers = _create_patient_with_headers(
            client, "other_history_patient@example.com"
        )
        now = datetime.now(timezone.utc)

        # 3 Food predictions for sample_patient at different timestamps
        p1 = AiPrediction(
            patient_id=sample_patient.id,
            model_name="food_recommendation",
            model_version="1.0",
            input_snapshot={"dish_name": "khichdi"},
            prediction_result={"prediction": 0, "class_probabilities": {"0": 0.85, "1": 0.15}},
            prediction_status="success",
            execution_time=0.11,
            created_at=now - timedelta(hours=3),
        )
        p2 = AiPrediction(
            patient_id=sample_patient.id,
            model_name="food_recommendation",
            model_version="1.0",
            input_snapshot={"dish_name": "roti"},
            prediction_result={"prediction": 1, "class_probabilities": {"0": 0.22, "1": 0.78}},
            prediction_status="success",
            execution_time=0.12,
            created_at=now - timedelta(hours=2),
        )
        p3 = AiPrediction(
            patient_id=sample_patient.id,
            model_name="food_recommendation",
            model_version="1.0",
            input_snapshot={"dish_name": "dosa"},
            prediction_result={"prediction": 1, "class_probabilities": {"0": 0.09, "1": 0.91}},
            prediction_status="success",
            execution_time=0.09,
            created_at=now - timedelta(hours=1),
        )
        # Non-food models for sample_patient (must be filtered out)
        non_food = AiPrediction(
            patient_id=sample_patient.id,
            model_name="health_trend",
            model_version="1.0",
            input_snapshot={"quarter": 4},
            prediction_result={"prediction": 2},
            prediction_status="success",
            execution_time=0.08,
            created_at=now,
        )
        # Food prediction for other_patient (must be isolated)
        other_pred = AiPrediction(
            patient_id=other_patient_id,
            model_name="food_recommendation",
            model_version="1.0",
            input_snapshot={"dish_name": "idli"},
            prediction_result={"prediction": 1, "class_probabilities": {"0": 0.30, "1": 0.70}},
            prediction_status="success",
            execution_time=0.10,
            created_at=now,
        )
        db_session.add_all([p1, p2, p3, non_food, other_pred])
        db_session.commit()

        # Page 1 (limit=2, offset=0) -> newest first: p3 (0.91), p2 (0.78)
        page1 = client.get(
            "/api/ai/research/predictions?limit=2&offset=0",
            headers=auth_headers,
        )
        assert page1.status_code == 200
        b1 = page1.json()
        assert b1["total"] == 3
        assert b1["has_more"] is True
        assert len(b1["items"]) == 2
        assert b1["items"][0]["prediction_id"] == str(p3.id)
        assert b1["items"][0]["predicted_class"] == 1
        assert b1["items"][0]["predicted_label"] == "ordered"
        assert b1["items"][0]["prediction_probability"] == 0.91
        assert "input_snapshot" not in b1["items"][0]
        assert b1["items"][1]["prediction_id"] == str(p2.id)

        # Page 2 (limit=2, offset=2) -> p1 (0.15)
        page2 = client.get(
            "/api/ai/research/predictions?limit=2&offset=2",
            headers=auth_headers,
        )
        assert page2.status_code == 200
        b2 = page2.json()
        assert b2["total"] == 3
        assert b2["has_more"] is False
        assert len(b2["items"]) == 1
        assert b2["items"][0]["prediction_id"] == str(p1.id)
        assert b2["items"][0]["predicted_class"] == 0
        assert b2["items"][0]["predicted_label"] == "not_ordered"

        # Other patient sees only their own 1 record
        other_res = client.get("/api/ai/research/predictions", headers=other_headers)
        assert other_res.status_code == 200
        assert other_res.json()["total"] == 1
        assert other_res.json()["items"][0]["prediction_id"] == str(other_pred.id)
