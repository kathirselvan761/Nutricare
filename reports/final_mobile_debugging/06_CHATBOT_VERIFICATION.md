# 06 — Chatbot Verification

- **Local Service (`http://127.0.0.1:8019/api/v1/chatbot/ready`)**: `200 {"status":"ready","gemini_configured":true,"model":"gemini-3.1-flash-lite","session_db_ok":true}`.
- **Fresh Multilingual Proxy Verification (`8011 -> 8019`)**:
  - **English** (`"What is diabetes?"`): **`200 OK`**
  - **Tamil** (`"சர்க்கரை நோய் என்றால் என்ன?"`): **`200 OK`**
  - **Tanglish** (`"Sugar disease pathi sollu"`): **`200 OK`**
- **Cloud Status (`https://nutricare-main-backend.vercel.app/api/v1/chatbot/sessions`)**: `503 {"detail":"Chatbot service is not configured"}` (missing `CHATBOT_SERVICE_URL` and `CHATBOT_SERVICE_KEY` in Vercel).
- **Safety**: `patient_facing_rag_allowed = false`, `clinical_use_allowed = false`. Zero Gemini keys in Android source/APK.
