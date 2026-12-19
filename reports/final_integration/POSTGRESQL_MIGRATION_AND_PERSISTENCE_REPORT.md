# Isolated PostgreSQL 16.16 Migration & Persistence Report

- Target: Local isolated test cluster (`127.0.0.1:55432 / nutricare_test`), never touching production/Supabase `.env`.
- Verifier: `Nutricare/backend/scripts/verify_local_pg_migrations.py` -> **PASS**.
- Forward migration `003_end_to_end_tables.sql`: 6 base tables -> **19 tables**.
- Check & unique constraint validation: Verified `food_action_suggestions.recommended_action` CHECK rejects invalid values (`IntegrityError`).
- Rollback `003_end_to_end_tables_rollback.sql`: Cleanly removed 13 additive tables while preserving all 6 base tables (`rollback_cleanly_preserved_base_tables = true`).
- Re-apply forward migration: Restored all **19 tables**.
