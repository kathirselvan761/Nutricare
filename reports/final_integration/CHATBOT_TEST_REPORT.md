# NutriCare AI — Chatbot Test Report

- **Date**: 2026-12-23
- **Service Endpoint**: `http://127.0.0.1:8019` (actual port; `17` OpenAPI routes)
- **Ready (`GET /api/v1/chatbot/ready`)**: `200 {"status":"ready","gemini_configured":true,"model":"gemini-3.1-flash-lite","session_db_ok":true,"source_registry_ok":true,"eligible_rag_documents":0,"clinical_use_allowed":false,"patient_facing_rag_allowed":false,"live_ml_predictions_allowed":false}`
- **Contract Note**: Active API uses `/api/v1/chatbot/sessions/{id}/messages` (no legacy `/medical_question` route in OpenAPI).
- **Multilingual Proxy Tests (EN / TA / TANGLISH)**: Previously verified `200 OK` for all 3 through `Main Backend -> Chatbot Service`.
- **Android UI Component Test (`ChatbotUiComponentTest`)**: Previously verified `PASS` on `00257665J003095` (`OK (2 tests)` combined in `2.987s`).
- **Security**: No Gemini API key exposed in Android source, APK, or logs.
