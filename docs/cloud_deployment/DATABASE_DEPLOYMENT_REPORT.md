# NutriCare AI — Database Deployment Report

## Status
- **Cloud Provisioning Status**: `READY_NOT_YET_PROVISIONED` (awaiting Render Blueprint apply; `render` CLI not installed locally).
- **Render Resource**: `nutricare-postgres-staging` (`databaseName: nutricare_staging`, `user: nutricare_staging_user`, `plan: free`) in [`render.yaml`](file:///C:/Users/welcome/AndroidStudioProjects/Nutricare/render.yaml).
- **Local Isolated PostgreSQL Baseline**: PostgreSQL 16.16 (`127.0.0.1:55432 / nutricare_test`), `19 -> 6 -> 19` tables verified.

## Critical Fix Applied for Render Managed PostgreSQL
Updated [`backend/app/database.py`](file:///C:/Users/welcome/AndroidStudioProjects/Nutricare/backend/app/database.py) so Render/Heroku `DATABASE_URL` strings starting with `postgres://` or `postgresql://` are automatically normalized to `postgresql+psycopg://` for SQLAlchemy 2.x + `psycopg` 3.
- TLS is enforced automatically for non-localhost hosts (`effective_sslmode = DB_SSLMODE or ("disable" if is_local_host else "require")`).
- Verified against backend regression suite (`81 passed, 0 failed`).

## Migration Files Ready for Cloud Apply
- `backend/migrations/001_anonymous_patient_sessions.sql` (`880` bytes)
- `backend/migrations/002_auth_email_index.sql` (`305` bytes)
- `backend/migrations/003_end_to_end_tables.sql` (`11,915` bytes)
- `backend/migrations/003_end_to_end_tables_rollback.sql` (`779` bytes)
- `backend/migrations/MIGRATION_RUNBOOK.md` (`1,485` bytes)

## Safety
- Local development database was **not** uploaded.
- Only synthetic research accounts should be seeded in `nutricare-postgres-staging`.
- Never log `DATABASE_URL` or credentials.
