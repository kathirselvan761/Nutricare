# 10 - Chatbot Tests

- **Service Endpoint**: `http://127.0.0.1:8019`
- **Readiness (`GET /api/v1/chatbot/ready`)**: `status: degraded`, `gemini_configured: false`, `session_db_ok: true`, `source_registry_ok: true`, `clinical_use_allowed: false`, `patient_facing_rag_allowed: false`, `live_ml_predictions_allowed: false`

| Test Case | Status | Details |
| --- | --- | --- |
| Chatbot FAB & UI Opening | `PASS` | Bottom-right circular FAB verified on physical device (`15_ai_chatbot.png`) |
| Session Creation (`POST /api/v1/chatbot/sessions`) | `PASS` | HTTP `200`, SQLite + PostgreSQL mirror persisted |
| Emergency Safety Response | `PASS` | Chest pain / breathing prompt returned `emergency=True` (`rule-based-safety`) |
| English Question | `PASS` (Fallback) | HTTP `200`, `response_type: deterministic_educational_fallback` |
| Tamil Question | `PASS` (Fallback) | HTTP `200`, deterministic educational response |
| Tanglish Question | `PASS` (Fallback) | HTTP `200`, deterministic educational response |
| Live Gemini API Integration | `BLOCKED` | `GEMINI_API_KEY` is not configured in `chatbot_service/.env`; fallback responses are NOT reported as Gemini calls |
