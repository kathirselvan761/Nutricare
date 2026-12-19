-- STEP 38 Migration: End-to-End Persistence Tables (Rollback)
-- Reverses ONLY 003_end_to_end_tables.sql cleanly without touching existing users,
-- doctors, doctor_patient_assignments, health_surveys, diet_surveys, or patient_sessions.

BEGIN;

DROP TABLE IF EXISTS feedback;
DROP TABLE IF EXISTS notification_preferences;
DROP TABLE IF EXISTS notifications;
DROP TABLE IF EXISTS chat_messages;
DROP TABLE IF EXISTS chat_sessions;
DROP TABLE IF EXISTS doctor_review_decisions;
DROP TABLE IF EXISTS doctor_review_requests;
DROP TABLE IF EXISTS dietary_monitoring;
DROP TABLE IF EXISTS meal_plan_items;
DROP TABLE IF EXISTS educational_meal_plans;
DROP TABLE IF EXISTS food_action_suggestions;
DROP TABLE IF EXISTS food_analysis_records;
DROP TABLE IF EXISTS food_logs;

COMMIT;
