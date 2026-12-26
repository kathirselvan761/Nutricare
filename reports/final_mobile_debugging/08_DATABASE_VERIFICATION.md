# 08 — Database Verification

- **Cloud Supabase (via Vercel)**: `GET /health` -> `200 {"status":"healthy","database":"connected"}`; `POST /api/patients/anonymous`, `GET /api/notifications`, and `GET /api/notifications/preferences` all returned **`200 OK`** (confirming `003` tables exist on Vercel's database).
- **Local `backend/.env` DB**: Has 20 older tables (`patient_food_logs`, older `notifications`/`notification_preferences`); guarded safely with savepoints (`db.begin_nested()`) so endpoints return `200 OK` instead of HTTP 500.
- **No destructive migrations executed; no credentials logged.**
