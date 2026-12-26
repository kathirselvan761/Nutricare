# 03 — Database Verification

- **Engine:** PostgreSQL `16.16`, compiled by Visual C++ build 1944, 64-bit
- **Host / Port / DB:** `127.0.0.1:55432` / `nutricare_test`
- **Cloud Isolation:** No production Supabase connection used.
- **Verified Tables (19):** `chat_messages` (12), `chat_sessions` (2), `diet_surveys` (25), `dietary_monitoring` (1), `doctor_patient_assignments` (8), `doctor_review_decisions` (3), `doctor_review_requests` (7), `doctors` (43), `educational_meal_plans` (7), `feedback` (0), `food_action_suggestions` (22), `food_analysis_records` (7), `food_logs` (10), `health_surveys` (26), `meal_plan_items` (0), `notification_preferences` (4), `notifications` (12), `patient_sessions` (134), `users` (132).
- **Note:** During testing, `postgres.exe` received a Ctrl+C exit (`0xC000013A`) once; backend correctly returned `503 {"status":"unhealthy","database":"disconnected"}` and recovered immediately to `200 {"status":"healthy","database":"connected"}` once PostgreSQL was restarted as a dedicated foreground daemon.
