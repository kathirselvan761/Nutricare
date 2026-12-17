-- Part J Migration: Historical Data & Patient Preferences (PREPARED - DO NOT EXECUTE WITHOUT APPROVAL)
-- Safe to run in Supabase SQL Editor once business rules and formulas are verified.
-- Preserves all existing tables and records.

CREATE TABLE IF NOT EXISTS patient_preferences (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    fitness_goal VARCHAR(100) NULL,
    cuisine_preferences TEXT[] NULL,
    dietary_notes TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS patient_food_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    food_name VARCHAR(200) NOT NULL,
    cuisine_type VARCHAR(100) NULL,
    meal_category VARCHAR(30) NOT NULL,
    consumed_at TIMESTAMPTZ NOT NULL,
    quantity_value NUMERIC(8, 2) NULL,
    quantity_unit VARCHAR(50) NULL,
    notes TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_patient_food_logs_patient_consumed
    ON patient_food_logs(patient_id, consumed_at DESC);

CREATE TABLE IF NOT EXISTS patient_weekly_compliance (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    iso_year SMALLINT NOT NULL,
    week_of_year SMALLINT NOT NULL CHECK (week_of_year BETWEEN 1 AND 53),
    month SMALLINT NOT NULL CHECK (month BETWEEN 1 AND 12),
    health_compliance_rate DOUBLE PRECISION NULL,
    previous_week_compliance DOUBLE PRECISION NULL,
    weekly_compliance_change DOUBLE PRECISION NULL,
    compliance_rolling_3weeks DOUBLE PRECISION NULL,
    compliance_rolling_4weeks DOUBLE PRECISION NULL,
    compliance_std_4weeks DOUBLE PRECISION NULL,
    calculation_version VARCHAR(50) NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (patient_id, iso_year, week_of_year)
);

CREATE INDEX IF NOT EXISTS idx_weekly_compliance_patient_time
    ON patient_weekly_compliance(patient_id, iso_year DESC, week_of_year DESC);

CREATE TABLE IF NOT EXISTS patient_quarterly_health_snapshots (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    snapshot_year SMALLINT NOT NULL,
    quarter SMALLINT NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    source_health_survey_id UUID NULL REFERENCES health_surveys(id) ON DELETE SET NULL,
    current_bmi DOUBLE PRECISION NOT NULL,
    previous_quarter_bmi DOUBLE PRECISION NULL,
    bmi_change DOUBLE PRECISION NULL,
    quarterly_bmi_difference DOUBLE PRECISION NULL,
    bmi_rolling_2quarters DOUBLE PRECISION NULL,
    compliance_rate DOUBLE PRECISION NULL,
    previous_quarter_compliance DOUBLE PRECISION NULL,
    compliance_improvement DOUBLE PRECISION NULL,
    quarterly_compliance_difference DOUBLE PRECISION NULL,
    compliance_rolling_2quarters DOUBLE PRECISION NULL,
    condition_severity_change DOUBLE PRECISION NULL,
    nutritional_gap_score DOUBLE PRECISION NULL,
    health_trend VARCHAR(50) NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (patient_id, snapshot_year, quarter)
);

CREATE INDEX IF NOT EXISTS idx_quarterly_health_patient_time
    ON patient_quarterly_health_snapshots(patient_id, snapshot_year DESC, quarter DESC);
