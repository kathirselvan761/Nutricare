-- Phase 1 Migration: Anonymous Patient Session Management
-- Safe to run in Supabase SQL Editor. Preserves all existing user records.

-- 1. Allow anonymous patients in users without email, password, or full_name
ALTER TABLE users
    ALTER COLUMN full_name DROP NOT NULL,
    ALTER COLUMN email DROP NOT NULL,
    ALTER COLUMN password_hash DROP NOT NULL;

-- 2. Create patient_sessions table storing only SHA-256 token hashes
CREATE TABLE IF NOT EXISTS patient_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash VARCHAR(64) NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    revoked_at TIMESTAMPTZ NULL
);

CREATE INDEX IF NOT EXISTS idx_patient_sessions_patient_id
    ON patient_sessions(patient_id);
