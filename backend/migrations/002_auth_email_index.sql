-- Phase 4 Auth Migration: Case-insensitive unique email index for registered users
-- Safe to run in Supabase SQL Editor. Preserves all existing anonymous and registered users.

CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_lower_unique
    ON users (LOWER(email))
    WHERE email IS NOT NULL;
