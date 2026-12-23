# NutriCare AI — Database Migration Report (Vercel / Managed PostgreSQL)

- **Date**: 2026-12-23
- **Staging Cloud DB Status**: `NOT_PROVISIONED` (no Neon/Supabase staging `DATABASE_URL` configured in environment)
- **Local Isolated PostgreSQL Baseline**: `127.0.0.1:55432 / nutricare_test` (verified with `81/81` backend `pytest` passing)

## Migration Files Inspected
- `backend/migrations/001_anonymous_patient_sessions.sql` (`880` bytes)
- `backend/migrations/002_auth_email_index.sql` (`305` bytes)
- `backend/migrations/003_end_to_end_tables.sql` (`11,915` bytes)
- `backend/migrations/003_end_to_end_tables_rollback.sql` (`779` bytes)

## Serverless Connection Handling (`backend/app/database.py`)
- Normalizes `postgres://` and `postgresql://` URLs to `postgresql+psycopg://`.
- Enforces `sslmode=require` for all non-localhost hosts.
- Uses `sqlalchemy.pool.NullPool` automatically when `VERCEL` or `AWS_LAMBDA_FUNCTION_NAME` is set, preventing connection exhaustion on managed PgBouncer / Neon pooled endpoints.

## Security Notice
- Remote commit `70a8141` on `origin/final/nutricare-ai` committed a plaintext Supabase `DB_PASSWORD` into `backend/.env.example`. Rotate that credential immediately and remove it from Git before connecting any cloud deployment.
