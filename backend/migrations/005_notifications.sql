-- Part S Migration: Role-Based Notification System & FCM Device Tokens
-- Safe to run in Supabase SQL Editor. Preserves all existing tables and records.

CREATE TABLE IF NOT EXISTS notifications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    recipient_role VARCHAR(20) NOT NULL,
    event_type VARCHAR(60) NOT NULL,
    title VARCHAR(200) NOT NULL,
    message TEXT NOT NULL,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    read_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_notifications_user_created
    ON notifications(user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS notification_preferences (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    push_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    meal_reminders_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    water_reminders_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    survey_reminders_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    appointment_updates_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    system_alerts_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    breakfast_time VARCHAR(5) NULL,
    lunch_time VARCHAR(5) NULL,
    dinner_time VARCHAR(5) NULL,
    water_interval_minutes INTEGER NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS device_tokens (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    fcm_token TEXT NOT NULL UNIQUE,
    platform VARCHAR(20) NOT NULL DEFAULT 'android',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_device_tokens_user_active
    ON device_tokens(user_id, is_active);
