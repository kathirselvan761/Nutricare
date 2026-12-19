import httpx

from app.main import app
from app.routers.chatbot_proxy import (
    ChatbotProxyClient,
    get_chatbot_proxy_client,
)


def _mock_transport():
    def handler(request):
        if request.url.path == "/api/v1/chatbot/integrated/contracts":
            return httpx.Response(200, json={"recommendation_engine_available": True})
        if request.url.path == "/api/v1/chatbot/sessions":
            return httpx.Response(200, json={"session_id": "session-001"})
        if request.url.path == "/api/v1/chatbot/integrated/complete-analysis":
            return httpx.Response(200, json={"success": True, "clinical_use_allowed": False})
        return httpx.Response(404, json={"detail": "not found"})

    return httpx.MockTransport(handler)


def test_chatbot_proxy_contracts_and_session(client):
    proxy = ChatbotProxyClient(
        base_url="https://chatbot.test",
        service_key="test-service-key-123456",
        transport=_mock_transport(),
    )
    app.dependency_overrides[get_chatbot_proxy_client] = lambda: proxy
    try:
        contracts = client.get("/api/v1/chatbot/integrated/contracts")
        assert contracts.status_code == 200
        assert contracts.json()["recommendation_engine_available"] is True

        session = client.post(
            "/api/v1/chatbot/sessions",
            headers={"Authorization": "Bearer invalid"},
            json={"title": "Test", "language": "english"},
        )
        assert session.status_code == 401
    finally:
        app.dependency_overrides.clear()


def test_chatbot_proxy_authenticated_session_and_complete(
    client,
    auth_headers,
):
    proxy = ChatbotProxyClient(
        base_url="https://chatbot.test",
        service_key="test-service-key-123456",
        transport=_mock_transport(),
    )
    app.dependency_overrides[get_chatbot_proxy_client] = lambda: proxy
    try:
        session = client.post(
            "/api/v1/chatbot/sessions",
            headers=auth_headers,
            json={"title": "Test", "language": "english"},
        )
        assert session.status_code == 200
        assert session.json()["session_id"] == "session-001"

        complete = client.post(
            "/api/v1/chatbot/integrated/complete-analysis",
            headers=auth_headers,
            json={
                "profile": {"patient_identifier": "synthetic"},
                "food_logs": [
                    {
                        "food_name": "Idli",
                        "quantity": 100,
                        "quantity_unit": "g",
                    }
                ],
                "query": "Explain this food",
            },
        )
        assert complete.status_code == 200
        assert complete.json()["clinical_use_allowed"] is False
    finally:
        app.dependency_overrides.clear()
