-- Phase 2 Migration Proposal: ai_predictions table for research-only ML inference logs
-- Safe to run in Supabase SQL Editor. Does not modify existing tables.

CREATE TABLE IF NOT EXISTS ai_predictions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    model_name VARCHAR(100) NOT NULL,
    model_version VARCHAR(50) NULL,
    input_snapshot JSONB NOT NULL,
    prediction_result JSONB NULL,
    prediction_status VARCHAR(30) NOT NULL,
    execution_time DOUBLE PRECISION NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_ai_predictions_patient_id
    ON ai_predictions(patient_id);
