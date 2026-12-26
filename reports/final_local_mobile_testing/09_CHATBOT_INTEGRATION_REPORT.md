# 09 — Chatbot Integration Report

- **Service Ready (`GET /api/v1/chatbot/ready`):** `200`, `status=ready`, `gemini_configured=true`, `model=gemini-3.1-flash-lite`, `session_db_ok=true`, `source_registry_ok=true`, `eligible_rag_documents=0`, `clinical_use_allowed=false`, `patient_facing_rag_allowed=false`.
- **Chatbot Automated Pytest (`tests/`):** **2,223 passed, 0 failed** in `78.45s`.
- **Live Multilingual Proxy Tests (via `http://127.0.0.1:8011`):**
  - Create session: `200`
  - English (`What is diabetes?`): `200`
  - Tamil (`சர்க்கரை நோய் என்றால் என்ன?`): `200`
  - Tanglish (`BP pathi sollu. Idli la enna nutrients iruku?`): `200`
  - History persistence (`GET /api/v1/chatbot/sessions/{id}`): `200`, `6` messages persisted.
- **Physical Device Compose UI Test (`ChatbotUiComponentTest`):** **PASS (`OK (1 test)`, 3.454s)**.
