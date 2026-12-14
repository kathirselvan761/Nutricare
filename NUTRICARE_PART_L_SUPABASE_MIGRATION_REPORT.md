# NutriCare AI – Part L: Supabase Historical Migration Verification Report

**Project:** `C:\Mini_project\Nutricare`  
**Migration File:** [004_historical_data.sql](file:///C:/Mini_project/Nutricare/backend/migrations/004_historical_data.sql)  
**Verification Date:** 2026-12-15  
**Safety Status:** `ML_RESEARCH_INFERENCE_ENABLED=false` (unchanged; read-only DB inspection only; no migrations executed automatically; no existing data modified)

---

## 1. Migration Execution Status

**Applied in Supabase PostgreSQL (`EXISTS=True` for all 4 tables)** — verified via read-only `information_schema` and `pg_indexes` queries.

---

## 2. Four-Table Verification Results (Live Supabase PostgreSQL)

### A. `public.patient_preferences` (`EXISTS=True`)
- **Columns:** `id` (`uuid`, `NO`, `gen_random_uuid()`), `patient_id` (`uuid`, `NO`), `fitness_goal` (`character varying`, `YES`), `cuisine_preferences` (`ARRAY`, `YES`), `dietary_notes` (`text`, `YES`), `created_at` (`timestamp with time zone`, `NO`, `now()`), `updated_at` (`timestamp with time zone`, `NO`, `now()`).
- **Primary Key & Unique:** `patient_preferences_pkey` (`id`), `patient_preferences_patient_id_key` (`patient_id`).
- **Foreign Key:** `patient_preferences_patient_id_fkey` (`patient_id` → `users.id`, `ON DELETE CASCADE`).

### B. `public.patient_food_logs` (`EXISTS=True`)
- **Columns:** `id` (`uuid`, `NO`, `gen_random_uuid()`), `patient_id` (`uuid`, `NO`), `food_name` (`character varying`, `NO`), `cuisine_type` (`character varying`, `YES`), `meal_category` (`character varying`, `NO`), `consumed_at` (`timestamp with time zone`, `NO`), `quantity_value` (`numeric`, `YES`), `quantity_unit` (`character varying`, `YES`), `notes` (`text`, `YES`), `created_at` (`timestamp with time zone`, `NO`, `now()`).
- **Primary Key & Indexes:** `patient_food_logs_pkey` (`id`), `idx_patient_food_logs_patient_consumed` (`patient_id, consumed_at DESC`).
- **Foreign Key:** `patient_food_logs_patient_id_fkey` (`patient_id` → `users.id`, `ON DELETE CASCADE`).

### C. `public.patient_weekly_compliance` (`EXISTS=True`)
- **Columns:** `id` (`uuid`, `NO`, `gen_random_uuid()`), `patient_id` (`uuid`, `NO`), `iso_year` (`smallint`, `NO`), `week_of_year` (`smallint`, `NO`), `month` (`smallint`, `NO`), `health_compliance_rate` / `previous_week_compliance` / `weekly_compliance_change` / `compliance_rolling_3weeks` / `compliance_rolling_4weeks` / `compliance_std_4weeks` (`double precision`, `YES`), `calculation_version` (`character varying`, `YES`), `created_at` & `updated_at` (`timestamp with time zone`, `NO`, `now()`).
- **Primary Key, Unique & Indexes:** `patient_weekly_compliance_pkey` (`id`), `patient_weekly_compliance_patient_id_iso_year_week_of_year_key` (`patient_id, iso_year, week_of_year`), `idx_weekly_compliance_patient_time` (`patient_id, iso_year DESC, week_of_year DESC`).
- **Foreign Key:** `patient_weekly_compliance_patient_id_fkey` (`patient_id` → `users.id`, `ON DELETE CASCADE`).

### D. `public.patient_quarterly_health_snapshots` (`EXISTS=True`)
- **Columns:** `id` (`uuid`, `NO`, `gen_random_uuid()`), `patient_id` (`uuid`, `NO`), `snapshot_year` (`smallint`, `NO`), `quarter` (`smallint`, `NO`), `source_health_survey_id` (`uuid`, `YES`), `current_bmi` (`double precision`, `NO`), `previous_quarter_bmi` / `bmi_change` / `quarterly_bmi_difference` / `bmi_rolling_2quarters` / `compliance_rate` / `previous_quarter_compliance` / `compliance_improvement` / `quarterly_compliance_difference` / `compliance_rolling_2quarters` / `condition_severity_change` / `nutritional_gap_score` (`double precision`, `YES`), `health_trend` (`character varying`, `YES`), `created_at` (`timestamp with time zone`, `NO`, `now()`).
- **Primary Key, Unique & Indexes:** `patient_quarterly_health_snapshots_pkey` (`id`), `patient_quarterly_health_snap_patient_id_snapshot_year_quar_key` (`patient_id, snapshot_year, quarter`), `idx_quarterly_health_patient_time` (`patient_id, snapshot_year DESC, quarter DESC`).
- **Foreign Keys:** `patient_quarterly_health_snapshots_patient_id_fkey` (`patient_id` → `users.id`, `ON DELETE CASCADE`), `patient_quarterly_health_snapshots_source_health_survey_id_fkey` (`source_health_survey_id` → `health_surveys.id`, `ON DELETE SET NULL`).

---

## 3. Verification SQL Queries (Reference)

```sql
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'public'
  AND table_name IN (
    'patient_preferences',
    'patient_food_logs',
    'patient_weekly_compliance',
    'patient_quarterly_health_snapshots'
  )
ORDER BY table_name;

SELECT table_name, column_name, data_type, is_nullable, column_default
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name IN (
    'patient_preferences',
    'patient_food_logs',
    'patient_weekly_compliance',
    'patient_quarterly_health_snapshots'
  )
ORDER BY table_name, ordinal_position;

SELECT tablename, indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename IN (
    'patient_preferences',
    'patient_food_logs',
    'patient_weekly_compliance',
    'patient_quarterly_health_snapshots'
  )
ORDER BY tablename, indexname;

SELECT
    tc.table_name,
    tc.constraint_name,
    tc.constraint_type,
    kcu.column_name,
    ccu.table_name AS foreign_table,
    ccu.column_name AS foreign_column,
    rc.delete_rule
FROM information_schema.table_constraints tc
LEFT JOIN information_schema.key_column_usage kcu
  ON tc.constraint_name = kcu.constraint_name AND tc.table_schema = kcu.table_schema
LEFT JOIN information_schema.constraint_column_usage ccu
  ON ccu.constraint_name = tc.constraint_name AND ccu.table_schema = tc.table_schema
LEFT JOIN information_schema.referential_constraints rc
  ON rc.constraint_name = tc.constraint_name AND rc.constraint_schema = tc.table_schema
WHERE tc.table_schema = 'public'
  AND tc.table_name IN (
    'patient_preferences',
    'patient_food_logs',
    'patient_weekly_compliance',
    'patient_quarterly_health_snapshots'
  )
ORDER BY tc.table_name, tc.constraint_type, tc.constraint_name;
```

---

## 4. SQLAlchemy Consistency & API Compatibility

- **SQLAlchemy Models ([historical.py](file:///C:/Mini_project/Nutricare/backend/app/models/historical.py)):** Every table name, column name, data type (`UUID`, `ARRAY(Text)`, `Numeric(8, 2)`, `SmallInteger`, `Float`, `String`, `Text`, `DateTime(timezone=True)`), `ON DELETE CASCADE`/`SET NULL`, unique constraint, and default matches the live Supabase schema.
- **API Endpoints ([historical.py](file:///C:/Mini_project/Nutricare/backend/app/routers/historical.py)):**
  - Patient endpoints (`/api/patients/me/preferences`, `/api/patients/me/food-logs`, `/api/patients/me/compliance-history`, `/api/patients/me/health-snapshots`) are compatible with the live schema.
  - Doctor read-only endpoints (`/api/doctors/patients/{patient_id}/preferences`, `/food-logs`, `/compliance-history`, `/health-snapshots`) are compatible with the live schema.

---

## 5. Security Verification

- Patient ownership enforced via `get_current_patient` (`401` unauthenticated, `403` cross-patient delete).
- Doctor read-only access enforced via `require_approved_doctor` + `_get_assigned_patient_or_403` (`403` for pending/unassigned doctors and patients; `405` on write attempts).

---

## 6. Test Results

Ran `.\venv\Scripts\python.exe -m pytest -v` in `C:\Mini_project\Nutricare\backend`:
- **91 passed, 0 failed** (1 unrelated Starlette `BlockingPortal` deprecation warning).

---

## 7. Outstanding Issues

1. Verified formulas for `health_compliance_rate`, `condition_severity_change`, `nutritional_gap_score`, and `health_trend` remain unconfirmed by the ML developer / project owner.
2. Numeric `SimpleImputer` metadata and `200` ML prediction response schemas remain pending from the ML training repository.
3. `ML_RESEARCH_INFERENCE_ENABLED` remains `false` pending explicit authorization for synthetic-data testing.
