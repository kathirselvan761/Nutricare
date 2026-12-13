import httpx
import pytest

from app.services import ai_service

HEALTH_PAYLOAD = {
    "status": "healthy",
    "project": "NutriCare AI",
    "total_models": 3,
    "loaded_models": 3,
    "failed_models": 0,
    "clinical_use_allowed": False,
}

MODELS_PAYLOAD = {
    "project": "NutriCare AI",
    "total_models": 3,
    "loaded_models": 3,
    "total_input_features": 50,
    "models": {
        "food_recommendation": {
            "status": "LOADED",
            "algorithm": "LightGBM",
            "task": "classification",
            "feature_count": 28,
            "clinical_use_allowed": False,
        },
        "dietary_compliance": {
            "status": "LOADED",
            "algorithm": "LightGBM",
            "task": "regression",
            "feature_count": 8,
            "clinical_use_allowed": False,
        },
        "health_trend": {
            "status": "LOADED",
            "algorithm": "XGBoost",
            "task": "classification",
            "feature_count": 14,
            "clinical_use_allowed": False,
        },
    },
    "clinical_use_allowed": False,
}

SAFETY_PAYLOAD = {
    "project": "NutriCare AI",
    "mode": "RESEARCH_ONLY",
    "clinical_deployment": "NOT APPROVED",
    "clinical_use_allowed": False,
    "patient_predictions_enabled": False,
    "message": "This system is a research prototype.",
}


def _patch_httpx(monkeypatch, handler):
    transport = httpx.MockTransport(handler)
    original_async_client = httpx.AsyncClient

    def _mock_client(*args, **kwargs):
        kwargs["transport"] = transport
        return original_async_client(*args, **kwargs)

    monkeypatch.setattr(ai_service.httpx, "AsyncClient", _mock_client)


@pytest.fixture(autouse=True)
def _clear_cache():
    ai_service.clear_ai_status_cache()
    yield
    ai_service.clear_ai_status_cache()


class TestAIStatusEndpoints:
    """Tests for /api/ai/* endpoints with mocked external ML server."""

    def test_ai_server_available_and_all_models_loaded(self, client, monkeypatch):
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/health":
                return httpx.Response(200, json=HEALTH_PAYLOAD)
            if request.url.path == "/models":
                return httpx.Response(200, json=MODELS_PAYLOAD)
            if request.url.path == "/safety":
                return httpx.Response(200, json=SAFETY_PAYLOAD)
            return httpx.Response(404)

        _patch_httpx(monkeypatch, handler)

        health_res = client.get("/api/ai/health")
        assert health_res.status_code == 200
        assert health_res.json()["available"] is True
        assert health_res.json()["status"] == "healthy"

        models_res = client.get("/api/ai/models")
        assert models_res.status_code == 200
        assert models_res.json()["loaded_models"] == 3
        assert models_res.json()["models"]["food_recommendation"]["status"] == "LOADED"

        safety_res = client.get("/api/ai/safety")
        assert safety_res.status_code == 200
        assert safety_res.json()["mode"] == "RESEARCH_ONLY"

        status_res = client.get("/api/ai/status")
        assert status_res.status_code == 200
        body = status_res.json()
        assert body["overall_status"] == "available"
        assert body["ai_server"]["status"] == "healthy"
        assert body["models"]["food_recommendation"]["status"] == "LOADED"
        assert body["models"]["dietary_compliance"]["status"] == "LOADED"
        assert body["models"]["health_trend"]["status"] == "LOADED"
        assert body["safety"]["mode"] == "RESEARCH_ONLY"

    def test_ai_server_unavailable_connection_error(self, client, monkeypatch):
        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("Connection refused", request=request)

        _patch_httpx(monkeypatch, handler)

        res = client.get("/api/ai/health")
        assert res.status_code == 200
        assert res.json()["available"] is False
        assert res.json()["status"] == "unavailable"
        assert res.json()["error"] == "Unable to reach ML server"

        status_res = client.get("/api/ai/status")
        assert status_res.status_code == 200
        assert status_res.json()["overall_status"] == "unavailable"

    def test_one_model_unavailable_returns_degraded(self, client, monkeypatch):
        degraded_models = {
            **MODELS_PAYLOAD,
            "loaded_models": 2,
            "models": {
                **MODELS_PAYLOAD["models"],
                "health_trend": {
                    **MODELS_PAYLOAD["models"]["health_trend"],
                    "status": "FAILED",
                },
            },
        }

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/health":
                return httpx.Response(200, json=HEALTH_PAYLOAD)
            if request.url.path == "/models":
                return httpx.Response(200, json=degraded_models)
            if request.url.path == "/safety":
                return httpx.Response(200, json=SAFETY_PAYLOAD)
            return httpx.Response(404)

        _patch_httpx(monkeypatch, handler)

        status_res = client.get("/api/ai/status")
        assert status_res.status_code == 200
        body = status_res.json()
        assert body["overall_status"] == "degraded"
        assert body["models"]["health_trend"]["status"] == "FAILED"

    def test_safety_endpoint_unavailable_returns_degraded(self, client, monkeypatch):
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/health":
                return httpx.Response(200, json=HEALTH_PAYLOAD)
            if request.url.path == "/models":
                return httpx.Response(200, json=MODELS_PAYLOAD)
            if request.url.path == "/safety":
                return httpx.Response(503, json={"detail": "Service unavailable"})
            return httpx.Response(404)

        _patch_httpx(monkeypatch, handler)

        safety_res = client.get("/api/ai/safety")
        assert safety_res.status_code == 200
        assert safety_res.json()["available"] is False
        assert safety_res.json()["http_status"] == 503

        status_res = client.get("/api/ai/status")
        assert status_res.status_code == 200
        assert status_res.json()["overall_status"] == "degraded"
        assert status_res.json()["safety"]["available"] is False

    def test_invalid_json_response_handled_safely(self, client, monkeypatch):
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, content=b"not-valid-json{{{")

        _patch_httpx(monkeypatch, handler)

        res = client.get("/api/ai/models")
        assert res.status_code == 200
        assert res.json()["available"] is False
        assert res.json()["status"] == "unavailable"
        assert res.json()["error"] == "Invalid JSON response from ML server"

    def test_timeout_handling(self, client, monkeypatch):
        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("Timed out", request=request)

        _patch_httpx(monkeypatch, handler)

        res = client.get("/api/ai/health")
        assert res.status_code == 200
        assert res.json()["available"] is False
        assert res.json()["status"] == "unavailable"
        assert res.json()["error"] == "ML server request timed out"
