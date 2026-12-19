import httpx

from app.main import app
from app.routers.chatbot_proxy import ChatbotProxyClient, get_chatbot_proxy_client
from app.routers.ml_proxy import MLProxyClient, get_ml_proxy_client


def _mock_ml_transport(*, timeout_paths: set[str] | None = None):
    timeout_paths = timeout_paths or set()

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path in timeout_paths:
            raise httpx.ReadTimeout("Simulated ML timeout")
        if path == "/health":
            return httpx.Response(
                200,
                json={"status": "healthy", "total_models": 3, "loaded_models": 3, "clinical_use_allowed": False},
            )
        if path == "/models":
            return httpx.Response(
                200,
                json={
                    "total_models": 3,
                    "loaded_models": 3,
                    "total_input_features": 50,
                    "models": {
                        "food_recommendation": {"status": "LOADED", "algorithm": "LightGBM", "feature_count": 28},
                        "dietary_compliance": {"status": "LOADED", "algorithm": "LightGBM", "feature_count": 8},
                        "health_trend": {"status": "LOADED", "algorithm": "XGBoost", "feature_count": 14},
                    },
                    "clinical_use_allowed": False,
                },
            )
        if path == "/safety":
            return httpx.Response(
                200,
                json={
                    "mode": "RESEARCH_ONLY",
                    "clinical_use_allowed": False,
                    "patient_predictions_enabled": False,
                    "research_predictions_enabled": False,
                },
            )
        if path == "/models/food_recommendation":
            return httpx.Response(
                200,
                json={
                    "model_name": "food_recommendation",
                    "status": "LOADED",
                    "algorithm": "LightGBM",
                    "task": "classification",
                    "feature_count": 28,
                    "input_features": ["age"] * 28,
                    "classes": [0, 1],
                    "clinical_use_allowed": False,
                },
            )
        if path == "/predict/food":
            return httpx.Response(
                200,
                json={
                    "status": "SUCCESS",
                    "model": "food_recommendation",
                    "prediction": 0,
                    "class_probabilities": {"0": 0.61, "1": 0.39},
                    "input_feature_count": 28,
                    "interpretation": "Synthetic food ordering prediction. Not nutritional suitability.",
                    "clinical_use_allowed": False,
                    "patient_consumption_allowed": False,
                },
            )
        if path == "/recommendation/supported-diseases":
            return httpx.Response(
                200,
                json={
                    "supported_diseases": [
                        {"disease_id": "type2_diabetes", "disease_name": "Type 2 Diabetes", "review_status": "REVIEW_REQUIRED"}
                    ],
                    "clinical_use_allowed": False,
                },
            )
        if path == "/recommendation/explain-disease":
            return httpx.Response(
                200,
                json={
                    "status": "REVIEW_REQUIRED",
                    "disease_name": "type2_diabetes",
                    "description": "Metabolic glucose regulation education.",
                    "clinical_use_allowed": False,
                },
            )
        if path == "/recommendation/food-alternatives":
            return httpx.Response(
                200,
                json={
                    "request_id": "alt-1",
                    "status": "REVIEW_REQUIRED",
                    "alternatives": [{"food_name": "Ragi Ball", "reason": "Lower glycemic swap"}],
                    "clinical_use_allowed": False,
                },
            )
        if path in ("/recommendation/meal-plan", "/recommendation/weekly-meal-plan"):
            return httpx.Response(
                200,
                json={
                    "status": "INSUFFICIENT_EVIDENCE",
                    "mode": "RESEARCH_ONLY",
                    "reason": "Unverified nutrition records excluded fail-closed.",
                    "clinical_use_allowed": False,
                },
            )
        return httpx.Response(404, json={"detail": "Not found"})

    return httpx.MockTransport(handler)


def test_ml_status_contracts_and_locked_predictions(client, auth_headers):
    locked_proxy = MLProxyClient(
        base_url="https://ml.test",
        research_api_key="",
        recommendation_api_key="rec-key",
        research_proxy_enabled=False,
        transport=_mock_ml_transport(),
    )
    app.dependency_overrides[get_ml_proxy_client] = lambda: locked_proxy
    try:
        unauth = client.get("/api/ml/status")
        assert unauth.status_code == 401

        st = client.get("/api/ml/status", headers=auth_headers)
        assert st.status_code == 200
        body = st.json()
        assert body["total_models"] == 3
        assert body["total_input_features"] == 50
        assert body["clinical_use_allowed"] is False
        assert body["live_patient_ml_predictions_allowed"] is False
        assert body["research_proxy_enabled"] is False

        m1 = client.get("/api/ml/models/food_recommendation", headers=auth_headers)
        assert m1.status_code == 200
        assert m1.json()["feature_count"] == 28

        bad_model = client.get("/api/ml/models/unknown_model", headers=auth_headers)
        assert bad_model.status_code == 404

        pred_locked = client.post(
            "/api/ml/research/predict/food",
            headers=auth_headers,
            json={"synthetic_data": True, "features": {"age": 35}},
        )
        assert pred_locked.status_code == 403
    finally:
        app.dependency_overrides.clear()


def test_ml_authorized_synthetic_and_nutrition_engine_endpoints(client, auth_headers):
    enabled_proxy = MLProxyClient(
        base_url="https://ml.test",
        research_api_key="res-key",
        recommendation_api_key="rec-key",
        research_proxy_enabled=True,
        transport=_mock_ml_transport(),
    )
    app.dependency_overrides[get_ml_proxy_client] = lambda: enabled_proxy
    try:
        non_synth = client.post(
            "/api/ml/research/predict/food",
            headers=auth_headers,
            json={"synthetic_data": False, "features": {"age": 35}},
        )
        assert non_synth.status_code == 403

        pred_ok = client.post(
            "/api/ml/research/predict/food",
            headers=auth_headers,
            json={"synthetic_data": True, "features": {"age": 35}},
        )
        assert pred_ok.status_code == 200
        assert pred_ok.json()["clinical_use_allowed"] is False
        assert pred_ok.json()["live_patient_ml_predictions_allowed"] is False
        assert "Not nutritional suitability" in pred_ok.json()["interpretation"]

        sup = client.get("/api/nutrition/supported-diseases", headers=auth_headers)
        assert sup.status_code == 200
        assert sup.json()["clinical_use_allowed"] is False

        dis = client.post(
            "/api/nutrition/explain-disease",
            headers=auth_headers,
            json={"disease": "type2_diabetes"},
        )
        assert dis.status_code == 200
        assert dis.json()["status"] == "REVIEW_REQUIRED"

        alt = client.post(
            "/api/nutrition/food-alternatives",
            headers=auth_headers,
            json={"food_name": "White Rice", "use_verified_synthetic_profile_if_incomplete": True},
        )
        assert alt.status_code == 200
        assert alt.json()["clinical_use_allowed"] is False

        plan = client.post(
            "/api/nutrition/generate-meal-plan",
            headers=auth_headers,
            json={"scope": "weekly", "use_verified_synthetic_profile_if_incomplete": True},
        )
        assert plan.status_code == 200
        assert plan.json()["status"] == "INSUFFICIENT_EVIDENCE"
        assert plan.json()["scope"] == "weekly"
    finally:
        app.dependency_overrides.clear()


def test_ml_timeout_returns_504(client, auth_headers):
    timeout_proxy = MLProxyClient(
        base_url="https://ml.test",
        research_api_key="res-key",
        recommendation_api_key="rec-key",
        research_proxy_enabled=True,
        transport=_mock_ml_transport(timeout_paths={"/health"}),
    )
    app.dependency_overrides[get_ml_proxy_client] = lambda: timeout_proxy
    try:
        res = client.get("/api/ml/status", headers=auth_headers)
        assert res.status_code == 504
    finally:
        app.dependency_overrides.clear()


def test_chatbot_proxy_preserves_4xx_and_maps_5xx_to_502(client, auth_headers):
    def chatbot_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/missing-or-other"):
            return httpx.Response(404, json={"detail": "Session not found for current user"})
        if request.url.path.endswith("/server-boom"):
            return httpx.Response(500, json={"detail": "Internal error"})
        return httpx.Response(200, json={"ok": True})

    proxy = ChatbotProxyClient(
        base_url="https://chatbot.test",
        service_key="svc-key",
        transport=httpx.MockTransport(chatbot_handler),
    )
    app.dependency_overrides[get_chatbot_proxy_client] = lambda: proxy
    try:
        r_404 = client.get("/api/v1/chatbot/sessions/missing-or-other", headers=auth_headers)
        assert r_404.status_code == 404
        assert r_404.json()["detail"] == "Session not found for current user"

        r_500 = client.get("/api/v1/chatbot/sessions/server-boom", headers=auth_headers)
        assert r_500.status_code == 502
    finally:
        app.dependency_overrides.clear()


def test_ml_proxy_preserves_429_rate_limit(client, auth_headers):
    def ml_rate_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"detail": "Too many recommendation requests"}, headers={"Retry-After": "60"})

    proxy = MLProxyClient(
        base_url="https://ml.test",
        research_api_key="res-key",
        recommendation_api_key="rec-key",
        research_proxy_enabled=True,
        transport=httpx.MockTransport(ml_rate_handler),
    )
    app.dependency_overrides[get_ml_proxy_client] = lambda: proxy
    try:
        res = client.post("/api/nutrition/explain-disease", headers=auth_headers, json={"disease": "type2_diabetes"})
        assert res.status_code == 429
        assert res.headers.get("retry-after") == "60"
    finally:
        app.dependency_overrides.clear()
