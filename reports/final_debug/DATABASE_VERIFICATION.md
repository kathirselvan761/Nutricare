# Database Verification — NutriCare AI

- **Engine:** PostgreSQL `16.16` (64-bit, Windows)
- **Endpoint:** `127.0.0.1:55432` / `nutricare_test` (isolated local test cluster — production Supabase untouched)
- **Status:** **PASS** (listening PID `11752`, backend `/health` reports `"database":"connected"`)
- **Public Tables (19):** `chat_messages`, `chat_sessions`, `diet_surveys`, `dietary_monitoring`, `doctor_patient_assignments`, `doctor_review_decisions`, `doctor_review_requests`, `doctors`, `educational_meal_plans`, `feedback`, `food_action_suggestions`, `food_analysis_records`, `food_logs`, `health_surveys`, `meal_plan_items`, `notification_preferences`, `notifications`, `patient_sessions`, `users`.
