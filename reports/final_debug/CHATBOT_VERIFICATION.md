# Chatbot Verification — NutriCare AI

- **Service Ready:** `http://127.0.0.1:8019/api/v1/chatbot/ready` → `ready`, `gemini_configured=true`, `model=gemini-3.1-flash-lite`, `session_db_ok=true`, `source_registry_ok=true`.
- **Automated Pytest (`tests/`):** **2,223 / 2,223 PASSED** (`78.45s`).
- **Physical Device UI:** `ChatbotUiComponentTest` (**PASS**, 3.141s), `LivePhysicalDeviceIntegrationTest` (12 multilingual prompts incl. EN, Tamil, Tanglish, chest-pain emergency, 24 persisted messages — **PASS**).
- **Screenshots:** `photo/08_AI_Chatbot/` (`31_AI_Chatbot.png`, `32_Chatbot_Conversation_History.png`, `33_Chatbot_Tamil_Response.png`).
- **Safety Flags:** `clinical_use_allowed = false`, `patient_facing_rag_allowed = false`, `live_ml_predictions_allowed = false`.
