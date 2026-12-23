# NutriCare AI — Cloud API Test Report (Vercel)

- **Date**: 2026-12-23
- **Live Vercel HTTPS URL**: `NOT_DEPLOYED` (awaiting Vercel auth & managed PostgreSQL provisioning)
- **Cloud API Tests**: `PENDING_DEPLOYMENT`

## Verified Local Baseline (Not a Substitute for Live Cloud Tests)
- Main Backend (`http://127.0.0.1:8011`): `/health` `200 OK`; `pytest` **`81 passed, 0 failed`**.
- ML Service (`http://127.0.0.1:8020`): `3/3` models loaded (`food_recommendation`, `dietary_compliance`, `health_trend`); `clinical_use_allowed = false`.
- Chatbot Service (`http://127.0.0.1:8019`): `/api/v1/chatbot/ready` `200 OK`; EN/TA/Tanglish proxy responses `200 OK`.
- Safety-gated endpoints (`/api/nutrition/explain-food`, `/api/nutrition/explain-disease`): `403 Forbidden` while `ENABLE_RECOMMENDATION_RESEARCH=false` (expected).

## Required Live Tests Once Vercel Preview URL Is Active
1. `GET /health` -> `200 {"status":"healthy","database":"connected"}`
2. Patient register/login/logout & JWT isolation
3. Doctor register/pending block/admin approve & reject
4. Survey, food log, nutrition supported diseases & safety-gated responses
5. Chatbot proxy (EN/TA/Tanglish) with matching `CHATBOT_SERVICE_KEY`
6. Notification preferences & lock-screen-safe creation
