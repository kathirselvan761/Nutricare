# NutriCare AI – Part F: Historical Data Architecture Design

**Project:** `C:\Mini_project\Nutricare`  
**Backend:** `C:\Mini_project\Nutricare\backend`  
**Design Date:** 2026-12-14  
**Scope:** Design and audit only. No database migrations executed, no existing tables modified, no clinical formulas invented, and `ML_RESEARCH_INFERENCE_ENABLED=false` remains unchanged.

---

## 1. Existing Database Structures

Inspected all SQLAlchemy models in `backend/app/models/`, migrations in `backend/migrations/`, and routers in `backend/app/routers/`:

| Table | Model | Purpose | Supports Historical ML Features? |
| :--- | :--- | :--- | :--- |
| `users` | [User](file:///C:/Mini_project/Nutricare/backend/app/models/user.py) | Patients, doctors, admins (`UUID` PK, `role`, `is_active`) | Identity & FK root only |
| `patient_sessions` | `PatientSession` | Bearer session token hashes (`patient_id` FK -> `users.id` `ON DELETE CASCADE`) | No (auth only) |
| `doctors` | [Doctor](file:///C:/Mini_project/Nutricare/backend/app/models/doctor.py) | Doctor credentials & `verification_status` (`pending`/`approved`) | No |
| `doctor_patient_assignments` | [DoctorPatientAssignment](file:///C:/Mini_project/Nutricare/backend/app/models/doctor_patient_assignment.py) | Active doctor-patient links (`doctor_id`, `patient_id`, `status`) | Enforces doctor read-only access |
| `health_surveys` | [HealthSurvey](file:///C:/Mini_project/Nutricare/backend/app/models/health_survey.py) | Point-in-time health questionnaire (`age`, `gender`, `height_cm`, `weight_kg`, `diagnosed_conditions`, `activity_level`, etc.) | Partial (current BMI & condition flags only) |
| `diet_surveys` | [DietSurvey](file:///C:/Mini_project/Nutricare/backend/app/models/diet_survey.py) | Point-in-time dietary preferences, allergies, restrictions, sample meals (`JSONB`), general `food_consumption` (`JSONB`) | Partial (`allergies`, `dietary_restrictions` only; **not** a dated food log or weekly compliance record) |
| `ai_predictions` | [AiPrediction](file:///C:/Mini_project/Nutricare/backend/app/models/ai_prediction.py) | Research-only ML inference audit log (`input_snapshot`, `prediction_result`, `prediction_status`, `execution_time`) | Stores prediction outputs, not patient history |

---

## 2. Identified Gaps

1. **No Daily Food Logging:** `diet_surveys.breakfast/lunch/dinner/snacks` and `food_consumption` are static survey snapshots without timestamps, serving sizes, or dish identifiers.
2. **No Weekly Dietary Compliance Tracking:** None of the 8 `dietary_compliance` features (`health_compliance_rate`, `previous_week_compliance`, `weekly_compliance_change`, `compliance_rolling_3weeks`, `compliance_rolling_4weeks`, `compliance_std_4weeks`, `month`, `week_of_year`) can be computed from existing tables.
3. **No Quarterly Health Snapshots:** None of the longitudinal `health_trend` features (`previous_quarter_bmi`, `bmi_change`, `quarterly_bmi_difference`, `bmi_rolling_2quarters`, `condition_severity_change`, `nutritional_gap_score`, `compliance_rate`, `compliance_improvement`, `previous_quarter_compliance`, `quarterly_compliance_difference`, `compliance_rolling_2quarters`, `quarter`, `health_trend`) exist.
4. **Missing Patient Preference Inputs:** `fitness_goal` and `cuisine_preferences` (required by `food_recommendation`) are not stored on `users`, `health_surveys`, or `diet_surveys`.

---

## 3. Proposed Table Schemas (Design Only — Not Executed)

All proposed tables follow existing PostgreSQL conventions: `UUID PRIMARY KEY DEFAULT gen_random_uuid()`, `patient_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`, and `TIMESTAMPTZ NOT NULL DEFAULT NOW()`.

### 3.1 `patient_food_logs` (Daily Food Logging)

Supports meal tracking and provides candidate dish / consumption context for `food_recommendation` and future compliance aggregation.

| Column | PostgreSQL Type | Constraints / Default | Classification |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY DEFAULT gen_random_uuid()` | System key |
| `patient_id` | `UUID` | `NOT NULL REFERENCES users(id) ON DELETE CASCADE` | Ownership FK |
| `dish_name` | `VARCHAR(200)` | `NOT NULL` | Measurement / Patient input |
| `cuisine_type` | `VARCHAR(100)` | `NULL` | Measurement / Dish metadata |
| `meal_category` | `VARCHAR(30)` | `NOT NULL` (e.g., breakfast/lunch/dinner/snack) | Measurement / Context |
| `consumed_at` | `TIMESTAMPTZ` | `NOT NULL` | Measurement / Time context |
| `quantity_value` | `NUMERIC(8, 2)` | `NULL` | Measurement |
| `quantity_unit` | `VARCHAR(50)` | `NULL` (e.g., `g`, `ml`, `serving`, `bowl`) | Measurement |
| `dietary_notes` | `TEXT` | `NULL` | Optional patient input |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | Audit timestamp |

**Proposed Indexes:**
- `idx_patient_food_logs_patient_consumed ON patient_food_logs(patient_id, consumed_at DESC)`

---

### 3.2 `patient_weekly_compliance` (Weekly Compliance Records)

Stores one weekly compliance record per patient per ISO week/year to supply the 8 `dietary_compliance` features without fabricating history.

| Column | PostgreSQL Type | Constraints / Default | Classification |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY DEFAULT gen_random_uuid()` | System key |
| `patient_id` | `UUID` | `NOT NULL REFERENCES users(id) ON DELETE CASCADE` | Ownership FK |
| `iso_year` | `SMALLINT` | `NOT NULL` | Time key |
| `week_of_year` | `SMALLINT` | `NOT NULL CHECK (week_of_year BETWEEN 1 AND 53)` | Time key / ML feature |
| `month` | `SMALLINT` | `NOT NULL CHECK (month BETWEEN 1 AND 12)` | Time key / ML feature |
| `health_compliance_rate` | `DOUBLE PRECISION` | `NOT NULL` | **Requires verified external formula** |
| `previous_week_compliance` | `DOUBLE PRECISION` | `NULL` | Calculated from prior week's record |
| `weekly_compliance_change` | `DOUBLE PRECISION` | `NULL` | Calculated (`current - previous_week`) |
| `compliance_rolling_3weeks` | `DOUBLE PRECISION` | `NULL` | Calculated (3-week rolling mean) |
| `compliance_rolling_4weeks` | `DOUBLE PRECISION` | `NULL` | Calculated (4-week rolling mean) |
| `compliance_std_4weeks` | `DOUBLE PRECISION` | `NULL` | Calculated (4-week rolling std dev) |
| `calculation_version` | `VARCHAR(50)` | `NULL` | Tracks verified formula version |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | Audit timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | Audit timestamp |

**Proposed Indexes & Constraints:**
- `UNIQUE (patient_id, iso_year, week_of_year)`
- `idx_weekly_compliance_patient_time ON patient_weekly_compliance(patient_id, iso_year DESC, week_of_year DESC)`

---

### 3.3 `patient_quarterly_health_snapshots` (Quarterly Health Snapshots)

Stores one quarterly snapshot per patient per year/quarter for longitudinal tracking and the 14 `health_trend` features.

| Column | PostgreSQL Type | Constraints / Default | Classification |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY DEFAULT gen_random_uuid()` | System key |
| `patient_id` | `UUID` | `NOT NULL REFERENCES users(id) ON DELETE CASCADE` | Ownership FK |
| `snapshot_year` | `SMALLINT` | `NOT NULL` | Time key |
| `quarter` | `SMALLINT` | `NOT NULL CHECK (quarter BETWEEN 1 AND 4)` | Time key / ML feature |
| `source_health_survey_id` | `UUID` | `NULL REFERENCES health_surveys(id) ON DELETE SET NULL` | Traceability FK |
| `current_bmi` | `DOUBLE PRECISION` | `NOT NULL` | Calculated from `HealthSurvey` (`weight_kg / height_m^2`) |
| `previous_quarter_bmi` | `DOUBLE PRECISION` | `NULL` | Calculated from prior quarter snapshot |
| `bmi_change` | `DOUBLE PRECISION` | `NULL` | Calculated (verify exact definition vs. `quarterly_bmi_difference`) |
| `quarterly_bmi_difference` | `DOUBLE PRECISION` | `NULL` | Calculated (`current_bmi - previous_quarter_bmi`) |
| `bmi_rolling_2quarters` | `DOUBLE PRECISION` | `NULL` | Calculated (2-quarter rolling mean BMI) |
| `compliance_rate` | `DOUBLE PRECISION` | `NULL` | Calculated / aggregated from weekly compliance |
| `previous_quarter_compliance` | `DOUBLE PRECISION` | `NULL` | Calculated from prior quarter snapshot |
| `compliance_improvement` | `DOUBLE PRECISION` | `NULL` | Calculated (verify exact definition vs. `quarterly_compliance_difference`) |
| `quarterly_compliance_difference` | `DOUBLE PRECISION` | `NULL` | Calculated (`compliance_rate - previous_quarter_compliance`) |
| `compliance_rolling_2quarters` | `DOUBLE PRECISION` | `NULL` | Calculated (2-quarter rolling mean compliance) |
| `condition_severity_change` | `DOUBLE PRECISION` | `NULL` | **Requires verified external scoring method** |
| `nutritional_gap_score` | `DOUBLE PRECISION` | `NULL` | **Requires verified external scoring method** |
| `health_trend` | `VARCHAR(50)` | `NULL` | **Requires verified ML/external definition** |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | Audit timestamp |

**Proposed Indexes & Constraints:**
- `UNIQUE (patient_id, snapshot_year, quarter)`
- `idx_quarterly_health_patient_time ON patient_quarterly_health_snapshots(patient_id, snapshot_year DESC, quarter DESC)`

---

### 3.4 `patient_preferences` (Additional Patient Inputs for Food Recommendation)

Avoids altering `users` or overloading `diet_surveys` if kept separate, or can be added as nullable columns on `diet_surveys`:
- `id UUID PRIMARY KEY DEFAULT gen_random_uuid()`
- `patient_id UUID NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE`
- `fitness_goal VARCHAR(100) NULL`
- `cuisine_preferences TEXT[] NULL`
- `updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`

---

## 4. Relationships & Integration Design

```text
users (id)
 ├──< health_surveys (patient_id)         [existing point-in-time clinical baseline]
 ├──< diet_surveys (patient_id)           [existing allergies, restrictions, preferences]
 ├──< patient_preferences (patient_id)    [proposed: fitness_goal, cuisine_preferences]
 ├──< patient_food_logs (patient_id)      [proposed: dated meal logs & candidate dishes]
 ├──< patient_weekly_compliance (patient_id) [proposed: weekly adherence & rolling stats]
 ├──< patient_quarterly_health_snapshots (patient_id, source_health_survey_id -> health_surveys.id)
 ├──< ai_predictions (patient_id)         [existing: research ML inference audit]
 └──< doctor_patient_assignments (patient_id, doctor_id -> doctors.id) [existing: doctor read-only access]
```

- **With `HealthSurvey` & `DietSurvey`:** Static/baseline attributes (`age`, `gender`, `activity_level`, `height_cm`, `weight_kg`, `diagnosed_conditions`, `allergies`, `dietary_restrictions`) remain in `health_surveys` and `diet_surveys` without duplication.
- **With `AiPrediction`:** When research inference is enabled in the future, `feature_engineering.py` reads the latest surveys + historical tables to assemble `input_snapshot` saved in `ai_predictions`.
- **With Doctor Portal ([doctor.py](file:///C:/Mini_project/Nutricare/backend/app/routers/doctor.py)):** Approved doctors with an active `DoctorPatientAssignment` gain **read-only** `GET` access to their assigned patients' food logs, weekly compliance, and quarterly snapshots using `_get_assigned_patient_or_403()`.

---

## 5. Feature Mapping Summary

- **Food Recommendation (28):** `HealthSurvey` (`age`, `gender`, `activity_level`, `calculated_bmi`, `recorded_condition_count`, `condition_status_unknown`, 11 `has_*` flags) + `DietSurvey` (`allergies`, `dietary_restrictions`) + `patient_preferences` (`fitness_goal`, `cuisine_preferences`) + request/candidate-meal context (`dish_name`, `cuisine_type`, `context_time_of_day`, `context_day`, `context_season`, `hour_sin`, `hour_cos`, optionally seeded from `patient_food_logs`).
- **Dietary Compliance (8):** Sourced directly from `patient_weekly_compliance` (`health_compliance_rate`, `previous_week_compliance`, `weekly_compliance_change`, `compliance_rolling_3weeks`, `compliance_rolling_4weeks`, `compliance_std_4weeks`, `month`, `week_of_year`).
- **Health Trend (14):** Sourced directly from `patient_quarterly_health_snapshots` (`current_bmi`, `bmi_change`, `condition_severity_change`, `nutritional_gap_score`, `compliance_rate`, `compliance_improvement`, `previous_quarter_bmi`, `previous_quarter_compliance`, `quarterly_bmi_difference`, `quarterly_compliance_difference`, `bmi_rolling_2quarters`, `compliance_rolling_2quarters`, `quarter`, `health_trend`).

---

## 6. Security Considerations

- **Patient Ownership:** All patient endpoints (`POST`/`GET`/`PUT`/`DELETE` on food logs or preferences; `GET` on compliance/snapshots) must use `Depends(get_current_patient)` and derive `patient_id` exclusively from the authenticated Bearer session—never trusting a client-supplied `patient_id`.
- **Doctor Read-Only Access:** Doctor endpoints must use `Depends(require_approved_doctor)` and `_get_assigned_patient_or_403(doctor, patient_id, db)`, exposing `GET`-only views and preventing doctors from creating/editing patient logs or surveys.
- **Admin Role Preservation:** Admin remains scoped to doctor verification/management (`require_admin`); no unverified role escalation.
- **Cascade & Data Integrity:** `ON DELETE CASCADE` on `patient_id` ensures clean removal if a test user is deleted; `ON DELETE SET NULL` on `source_health_survey_id` preserves snapshot history if a survey row is replaced.

---

## 7. Required Business Rules

1. **No Data Fabrication:** If fewer than 4 weeks of `patient_weekly_compliance` or fewer than 2 quarters of `patient_quarterly_health_snapshots` exist, `feature_engineering.py` must raise `FeatureValidationError` (`422`) rather than filling missing windows with `0` or averages.
2. **One Record per Period:** Enforce `UNIQUE (patient_id, iso_year, week_of_year)` and `UNIQUE (patient_id, snapshot_year, quarter)` so duplicate weekly/quarterly records cannot skew rolling calculations.
3. **Consistent Timezone Boundary:** Compute `iso_year`, `week_of_year`, `month`, and `quarter` in UTC (or explicit patient timezone) consistently.
4. **No Clinical Prescriptions:** Neither food logs nor historical snapshots may generate automated medical diagnoses or treatment plans.

---

## 8. Unresolved Questions (Required Before Implementation)

1. **Compliance Formula:** How is `health_compliance_rate` calculated from `patient_food_logs` vs. `DietSurvey` targets, and is its unit `0.0–1.0` or `0–100`?
2. **Health Trend Scoring Formulas:** What are the exact definitions/scales for `condition_severity_change`, `nutritional_gap_score`, and `health_trend` (as an input feature), and how do `bmi_change` / `compliance_improvement` differ from `quarterly_bmi_difference` / `quarterly_compliance_difference`?
3. **Joblib Preprocessing Metadata:** Exact `encoder.categories_`, `SimpleImputer` strategies/statistics, `hour_sin`/`hour_cos` formula, and `context_time_of_day` / `context_day` / `context_season` / `fitness_goal` / `cuisine_preferences` vocabularies from the ML training repository.

---

## 9. Recommended Implementation Order

1. **Resolve ML Contract Questions:** Extract Joblib pipeline metadata and confirm compliance/severity/nutritional-gap formulas in the ML training repository.
2. **Database Migrations & Models:** Create `004_historical_tracking.sql` (for `patient_food_logs`, `patient_weekly_compliance`, `patient_quarterly_health_snapshots`, `patient_preferences`), verify in Supabase, and add SQLAlchemy models.
3. **Backend Services & APIs:** Implement patient-owned food-log & preference CRUD APIs, verified weekly/quarterly aggregation services, doctor read-only `GET` endpoints, and Pytest coverage.
4. **Android UI Integration:** Add food-logging and preference screens while preserving existing patient/doctor/admin flows.
5. **Research Inference Verification:** Wire verified historical builders into `feature_engineering.py` and test under `ML_RESEARCH_INFERENCE_ENABLED` only after safety approval.
