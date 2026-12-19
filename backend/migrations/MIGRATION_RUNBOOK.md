# NutriCare PostgreSQL Migration & Rollback Runbook (STEP 38 / STEP 45)

> **Safety Rule:** Always test migrations on an isolated local PostgreSQL database first. Never execute unreviewed production migrations against live Supabase/PostgreSQL without taking a verified database snapshot.

## Migration Order
1. `001_anonymous_patient_sessions.sql` — Nullable anonymous user fields + `patient_sessions` table
2. `002_auth_email_index.sql` — Case-insensitive unique email index
3. `003_end_to_end_tables.sql` — Additive persistence for `food_logs`, `food_analysis_records`, `food_action_suggestions`, `educational_meal_plans`, `meal_plan_items`, `dietary_monitoring`, `doctor_review_requests`, `doctor_review_decisions`, `chat_sessions`, `chat_messages`, `notifications`, `notification_preferences`, `feedback`

## Local Isolated Test Verification
Run the automated verification harness (initializes user-space PostgreSQL 16.16 on `127.0.0.1:55432`, tests forward apply, live FastAPI CRUD, constraint enforcement, rollback, and re-apply):
```powershell
.\backend\venv\Scripts\python.exe .\backend\scripts\verify_local_pg_migrations.py
```

## Rollback Procedure (Reversible STEP 38 Tables)
To cleanly drop only the 13 STEP 38 tables while leaving `users`, `doctors`, `doctor_patient_assignments`, `health_surveys`, `diet_surveys`, and `patient_sessions` intact:
```powershell
psql "$env:DATABASE_URL" -v ON_ERROR_STOP=1 -f backend/migrations/003_end_to_end_tables_rollback.sql
```
