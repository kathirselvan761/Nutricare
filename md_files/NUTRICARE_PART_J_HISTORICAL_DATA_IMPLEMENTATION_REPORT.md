# NutriCare AI – Part J: Historical Data Implementation Report

**Project:** `C:\Mini_project\Nutricare`  
**Backend:** `C:\Mini_project\Nutricare\backend`  
**Date:** 2026-12-14  
**Migration Status:** **PREPARED ONLY — NOT EXECUTED ON SUPABASE POSTGRESQL**  
**Safety Status:** `ML_RESEARCH_INFERENCE_ENABLED=false` (unchanged; no live ML predictions called; no existing tables modified)

---

## 1. Tables Prepared (SQLAlchemy + Migration SQL)

Prepared in [004_historical_data.sql](file:///C:/Mini_project/Nutricare/backend/migrations/004_historical_data.sql) and [historical.py](file:///C:/Mini_project/Nutricare/backend/app/models/historical.py):

1. **`patient_preferences` (`PatientPreference`):**
   - Stores `fitness_goal` (`VARCHAR(100)`), `cuisine_preferences` (`TEXT[]`), `dietary_notes` (`TEXT`), `created_at`, `updated_at`, with `patient_id` (`UUID UNIQUE REFERENCES users(id) ON DELETE CASCADE`).
   - Preserves existing `HealthSurvey` and `DietSurvey` tables untouched.
2. **`patient_food_logs` (`PatientFoodLog`):**
   - Stores `food_name`, `cuisine_type`, `meal_category` (`breakfast`/`lunch`/`dinner`/`snack`), `consumed_at` (`TIMESTAMPTZ`), `quantity_value` (`NUMERIC(8,2)`), `quantity_unit`, `notes`, `created_at`, indexed on `(patient_id, consumed_at DESC)`.
3. **`patient_weekly_compliance` (`PatientWeeklyCompliance`):**
   - Raw historical storage structure for `iso_year`, `week_of_year` (`1..53`), `month` (`1..12`), and nullable compliance metrics (`health_compliance_rate`, `previous_week_compliance`, `weekly_compliance_change`, `compliance_rolling_3weeks`, `compliance_rolling_4weeks`, `compliance_std_4weeks`, `calculation_version`) with `UNIQUE (patient_id, iso_year, week_of_year)`.
   - **No invented compliance calculation formula** was added.
4. **`patient_quarterly_health_snapshots` (`PatientQuarterlyHealthSnapshot`):**
   - Longitudinal snapshot structure for `snapshot_year`, `quarter` (`1..4`), `source_health_survey_id` (`REFERENCES health_surveys(id) ON DELETE SET NULL`), measured/calculated BMI fields (`current_bmi`, `previous_quarter_bmi`, `bmi_change`, `quarterly_bmi_difference`, `bmi_rolling_2quarters`), compliance fields, and nullable scoring fields (`condition_severity_change`, `nutritional_gap_score`, `health_trend`) with `UNIQUE (patient_id, snapshot_year, quarter)`.
   - **No invented clinical/nutritional gap or severity scores** were added.

---

## 2. API Endpoints Implemented

Implemented in [historical.py](file:///C:/Mini_project/Nutricare/backend/app/routers/historical.py) and registered in [main.py](file:///C:/Mini_project/Nutricare/backend/app/main.py):

### Patient-Owned Endpoints (`Depends(get_current_patient)`)
- `GET /api/patients/me/preferences` — Retrieve current patient's preferences (`404` if not yet set).
- `PUT /api/patients/me/preferences` — Create or update current patient's preferences.
- `POST /api/patients/me/food-logs` — Create a dated food log entry (`201 Created`).
- `GET /api/patients/me/food-logs` — List current patient's food logs ordered by `consumed_at DESC`, with optional `start_date` / `end_date` filtering (`422` if `start_date > end_date`).
- `DELETE /api/patients/me/food-logs/{log_id}` — Delete a food log entry owned by the current patient (`403` for another patient's log, `404` if missing).
- `GET /api/patients/me/compliance-history` — List stored weekly compliance records.
- `GET /api/patients/me/health-snapshots` — List stored quarterly health snapshots.

### Doctor Read-Only Endpoints (`Depends(require_approved_doctor)` + `_get_assigned_patient_or_403`)
- `GET /api/doctors/patients/{patient_id}/preferences`
- `GET /api/doctors/patients/{patient_id}/food-logs`
- `GET /api/doctors/patients/{patient_id}/compliance-history`
- `GET /api/doctors/patients/{patient_id}/health-snapshots`

---

## 3. Pydantic Schemas

Implemented in [historical.py](file:///C:/Mini_project/Nutricare/backend/app/schemas/historical.py) and exported in [__init__.py](file:///C:/Mini_project/Nutricare/backend/app/schemas/__init__.py):
- `PatientPreferenceUpsert`, `PatientPreferenceResponse` (validates non-blank `fitness_goal` and non-empty `cuisine_preferences` items)
- `PatientFoodLogCreate`, `PatientFoodLogResponse` (validates non-blank `food_name`, `meal_category` in `{"breakfast", "lunch", "dinner", "snack"}`, positive `quantity_value`, and normalizes naive/offset `consumed_at` datetimes to UTC)
- `PatientWeeklyComplianceResponse`
- `PatientQuarterlyHealthSnapshotResponse`

---

## 4. Security Verification

- **Patient Ownership:** `patient_id` is always derived from `get_current_patient` (Bearer token), never from request payloads. Unauthenticated requests return `401`; cross-patient deletes return `403`.
- **Doctor Read-Only Access:** Doctor endpoints verify `require_approved_doctor` (returning `(_, doctor)`) and `_get_assigned_patient_or_403`, blocking patients (`403`), pending doctors (`403`), and unassigned doctors (`403`). No write/delete endpoints are exposed to doctors.
- **Admin & Auth:** Existing admin, patient, doctor, and survey authentication flows are unchanged.

---

## 5. Missing Business Rules (Blockers Before Aggregation / Auto-Calculation)

1. **Compliance Calculation Formula:** Exact formula and unit (`0.0–1.0` vs `0–100`) to compute `health_compliance_rate` from `patient_food_logs` vs. `DietSurvey` targets, plus `ddof=0` vs `ddof=1` for `compliance_std_4weeks`.
2. **Quarterly Health Scoring Formulas:** Approved formulas/scales for `condition_severity_change`, `nutritional_gap_score`, and `health_trend`, plus whether `bmi_change` / `compliance_improvement` differ from `quarterly_*_difference`.
3. **Preference Normalization:** Confirming exact mapping between Android UI `cuisine_preferences` list and `food_recommendation`'s stringified weight-dict format.

---

## 6. Migration Status

- [004_historical_data.sql](file:///C:/Mini_project/Nutricare/backend/migrations/004_historical_data.sql) is **prepared only** and has **not** been executed against Supabase PostgreSQL. Run it manually in Supabase SQL Editor only after business rules and schemas are approved.

---

## 7. Test Results

Added [test_historical_data.py](file:///C:/Mini_project/Nutricare/backend/tests/test_historical_data.py) and ran `.\venv\Scripts\python.exe -m pytest -v` in `C:\Mini_project\Nutricare\backend`:
- **90 passed, 0 failed** (1 unrelated Starlette `BlockingPortal` deprecation warning), including 4 new historical data test cases (preferences upsert/get/validation, food log CRUD + UTC date handling + range validation, patient ownership/`401`/`403`, and doctor read-only assigned vs. unassigned access) and all 86 existing tests.

---

## 8. Remaining Blockers

1. Approval and manual execution of [004_historical_data.sql](file:///C:/Mini_project/Nutricare/backend/migrations/004_historical_data.sql) in Supabase PostgreSQL.
2. Verified compliance, severity, and nutritional-gap formulas from the ML developer / project owner.
3. Numeric `SimpleImputer` metadata and `200` prediction response schemas from the ML training repository.
