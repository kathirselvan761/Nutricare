# 02 — Backend Connection Report

- **Updated Default Cloud URL** (`app/build.gradle.kts:22`): Replaced old `https://nutricare-main-backend.onrender.com/` with `https://nutricare-main-backend.vercel.app/`.
- **Live Vercel Production Probes**:
  - `GET /` -> `200 {"message":"Welcome to NutriCare AI Backend","status":"running"}`
  - `GET /health` -> `200 {"status":"healthy","database":"connected"}`
  - `GET /openapi.json` -> `200 OK` (`65` routes, `78,108` bytes)
  - `POST /api/patients/anonymous` -> `200 OK`
  - `GET /api/notifications` -> `200 []`
  - `GET /api/notifications/preferences` -> `200 OK`
  - `GET /api/ml/status` -> `503 {"detail":"ML service is not configured"}` (**missing `ML_SERVICE_URL` in Vercel**)
  - `GET /api/nutrition/supported-diseases` -> `503 {"detail":"ML service is not configured"}` (**missing `ML_SERVICE_URL` in Vercel**)
  - `POST /api/v1/chatbot/sessions` -> `503 {"detail":"Chatbot service is not configured"}` (**missing `CHATBOT_SERVICE_URL`/`CHATBOT_SERVICE_KEY` in Vercel**)
- **Missing New Routes on Production Alias (`e105ba8`)**: `/api/admin/patients`, `/api/patients/me/doctors` exist in `d7e7180` (preview) and locally, not yet promoted to Vercel production.
- **Older Render ML URL (`https://nutricare-new-ml-model.onrender.com`)**: `ReadTimeout` (30s) on `/health`, `/models`, `/recommendation/health`.
