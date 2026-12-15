# NutriCare AI – Part K: Historical Data Backend Verification Report

**Project:** `C:\Mini_project\Nutricare`  
**Backend:** `C:\Mini_project\Nutricare\backend`  
**Date:** 2026-12-15  
**Migration Execution Status:** **NOT EXECUTED** (`004_historical_data.sql` verified for manual Supabase execution)  
**Safety Status:** `ML_RESEARCH_INFERENCE_ENABLED=false` (unchanged; no live ML predictions called; no existing production tables modified)

---

## 1. Files Inspected & Updated

- [004_historical_data.sql](file:///C:/Mini_project/Nutricare/backend/migrations/004_historical_data.sql)
- [historical.py](file:///C:/Mini_project/Nutricare/backend/app/models/historical.py) (models)
- [historical.py](file:///C:/Mini_project/Nutricare/backend/app/schemas/historical.py) (schemas)
- [historical.py](file:///C:/Mini_project/Nutricare/backend/app/routers/historical.py) (router)
- [__init__.py](file:///C:/Mini_project/Nutricare/backend/app/models/__init__.py) & [__init__.py](file:///C:/Mini_project/Nutricare/backend/app/schemas/__init__.py)
- [main.py](file:///C:/Mini_project/Nutricare/backend/app/main.py)
- [conftest.py](file:///C:/Mini_project/Nutricare/backend/tests/conftest.py)
- [test_historical_data.py](file:///C:/Mini_project/Nutricare/backend/tests/test_historical_data.py) (expanded with doctor read-only/pending-doctor and data integrity tests)

---

## 2. Model & Router Registration Results

Verified directly against `app.main`:
- **All 11 SQLAlchemy tables registered in `Base.metadata.tables`:**
  `users`, `doctors`, `health_surveys`, `diet_surveys`, `doctor_patient_assignments`, `patient_sessions`, `ai_predictions`, `patient_preferences`, `patient_food_logs`, `patient_weekly_compliance`, `patient_quarterly_health_snapshots`.
- **All 11 historical routes registered on FastAPI `app`:**
  - Patient: `GET/PUT /api/patients/me/preferences`, `POST/GET /api/patients/me/food-logs`, `DELETE /api/patients/me/food-logs/{log_id}`, `GET /api/patients/me/compliance-history`, `GET /api/patients/me/health-snapshots`.
  - Doctor (read-only): `GET /api/doctors/patients/{patient_id}/preferences`, `GET /api/doctors/patients/{patient_id}/food-logs`, `GET /api/doctors/patients/{patient_id}/compliance-history`, `GET /api/doctors/patients/{patient_id}/health-snapshots`.

---

## 3. Migration Comparison (`004_historical_data.sql` vs. SQLAlchemy Models)

| Table | Columns & Types | UUID & Timestamp Defaults | Foreign Keys & `ON DELETE` | Unique Constraints & Indexes | Nullable Alignment |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `patient_preferences` | Match (`UUID`, `VARCHAR(100)`, `TEXT[]`, `TEXT`, `TIMESTAMPTZ`) | `gen_random_uuid()`, `NOW()` match | `patient_id -> users(id) ON DELETE CASCADE` matches | `UNIQUE (patient_id)` matches | Minor: SQL has `NOT NULL DEFAULT NOW()` on `created_at`/`updated_at`; SQLAlchemy relies on `server_default=text("NOW()")` (safe) |
| `patient_food_logs` | Match (`UUID`, `VARCHAR(200/100/30/50)`, `TIMESTAMPTZ`, `NUMERIC(8,2)`, `TEXT`) | `gen_random_uuid()`, `NOW()` match | `patient_id -> users(id) ON DELETE CASCADE` matches | `idx_patient_food_logs_patient_consumed` on `(patient_id, consumed_at DESC)` | Match |
| `patient_weekly_compliance` | Match (`UUID`, `SMALLINT`, `DOUBLE PRECISION`/`Float`, `VARCHAR(50)`, `TIMESTAMPTZ`) | `gen_random_uuid()`, `NOW()` match | `patient_id -> users(id) ON DELETE CASCADE` matches | `UNIQUE (patient_id, iso_year, week_of_year)`, `CHECK` constraints `1..53` & `1..12`, `idx_weekly_compliance_patient_time` | All compliance metrics nullable until formula is approved |
| `patient_quarterly_health_snapshots` | Match (`UUID`, `SMALLINT`, `DOUBLE PRECISION`/`Float`, `VARCHAR(50)`, `TIMESTAMPTZ`) | `gen_random_uuid()`, `NOW()` match | `patient_id -> users(id) ON DELETE CASCADE`; `source_health_survey_id -> health_surveys(id) ON DELETE SET NULL` | `UNIQUE (patient_id, snapshot_year, quarter)`, `CHECK` `1..4`, `idx_quarterly_health_patient_time` | `current_bmi` `NOT NULL`; scoring fields nullable until approved |

**Result:** No schema-breaking mismatches found.

---

## 4. Security Verification

Verified via automated tests in [test_historical_data.py](file:///C:/Mini_project/Nutricare/backend/tests/test_historical_data.py):
- **Patient ownership:** `patient_id` is derived exclusively from `get_current_patient`. Unauthenticated requests return `401`; cross-patient `DELETE /api/patients/me/food-logs/{log_id}` returns `403`; `GET` returns only the authenticated patient's rows.
- **Doctor read-only access:** Approved assigned doctors can `GET` patient preferences, food logs, compliance history, and health snapshots (`200`). Unassigned patients return `403`. `POST` on `/api/doctors/patients/{patient_id}/food-logs` returns `405 Method Not Allowed`.
- **Unapproved/non-doctor rejection:** Pending doctors receive `403`; patients calling `/api/doctors/patients/...` receive `403`.
- **Existing auth unaffected:** Admin, doctor portal, patient session, and email/password auth suites all continue passing.

---

## 5. Data Integrity Verification

Verified via automated tests:
- **Duplicate weekly records:** Inserting two `PatientWeeklyCompliance` rows with the same `(patient_id, iso_year, week_of_year)` raises `IntegrityError`.
- **Duplicate quarterly records:** Inserting two `PatientQuarterlyHealthSnapshot` rows with the same `(patient_id, snapshot_year, quarter)` raises `IntegrityError`.
- **UTC timestamps:** Naive and timezone-offset `consumed_at` datetimes are normalized to UTC; `start_date > end_date` returns `422`.
- **Invalid dates / negative quantities / missing required fields / invalid UUIDs:** `quantity_value <= 0` (`-2`, `0`), `"not-a-date"`, omitted required fields (`food_name`/`meal_category`/`consumed_at`), and non-UUID `patient_id` on doctor routes all return `422`.

---

## 6. Migration Readiness (Supabase Safe Execution Checklist)

`004_historical_data.sql` **can safely be applied** to the existing Supabase PostgreSQL database because it uses `CREATE TABLE IF NOT EXISTS` and `CREATE INDEX IF NOT EXISTS`, adds only 4 new tables, and performs zero `ALTER`/`DROP`/`DELETE` operations on existing tables.

**Manual Execution Checklist:**
1. Confirm business rules and formulas are approved for production tracking (or run as schema-only preparation with nullable scoring columns).
2. Open Supabase SQL Editor and execute [004_historical_data.sql](file:///C:/Mini_project/Nutricare/backend/migrations/004_historical_data.sql).
3. Run read-only verification queries against `information_schema.tables`, `information_schema.columns`, `pg_indexes`, and `information_schema.table_constraints` to confirm all 4 tables, unique constraints, indexes, and foreign keys exist.
4. Confirm existing tables (`users`, `doctors`, `health_surveys`, `diet_surveys`, `ai_predictions`) retain all existing row counts.

---

## 7. Regression Test Results

Ran `.\venv\Scripts\python.exe -m pytest -v` in `C:\Mini_project\Nutricare\backend`:
- **91 passed, 0 failed** (1 unrelated Starlette `BlockingPortal` deprecation warning), covering all 5 historical data tests and all 86 existing tests.

---

## 8. Outstanding Issues

1. `004_historical_data.sql` has not yet been executed in Supabase (awaiting explicit approval).
2. Verified formulas for `health_compliance_rate`, `condition_severity_change`, `nutritional_gap_score`, and `health_trend` remain unconfirmed by the ML developer / project owner.
3. Numeric `SimpleImputer` metadata and `200` ML response schemas remain pending from the ML training repository.
