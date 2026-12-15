# NutriCare AI – Part E: Backend Feature Engineering Audit Report

**Project:** `C:\Mini_project\Nutricare`  
**Backend:** `C:\Mini_project\Nutricare\backend`  
**Audit Date:** 2026-12-14  
**Research Safety Status:** `ML_RESEARCH_INFERENCE_ENABLED=false` (unchanged; no live prediction requests executed)

---

## 1. Inspected Components

- [feature_engineering.py](file:///C:/Mini_project/Nutricare/backend/app/services/feature_engineering.py)
- [ai_prediction.py](file:///C:/Mini_project/Nutricare/backend/app/routers/ai_prediction.py)
- [health_survey.py](file:///C:/Mini_project/Nutricare/backend/app/models/health_survey.py) & [health_survey.py](file:///C:/Mini_project/Nutricare/backend/app/schemas/health_survey.py)
- [diet_survey.py](file:///C:/Mini_project/Nutricare/backend/app/models/diet_survey.py) & [diet_survey.py](file:///C:/Mini_project/Nutricare/backend/app/schemas/diet_survey.py)
- [user.py](file:///C:/Mini_project/Nutricare/backend/app/models/user.py) & [__init__.py](file:///C:/Mini_project/Nutricare/backend/app/models/__init__.py)
- [001_anonymous_patient_sessions.sql](file:///C:/Mini_project/Nutricare/backend/migrations/001_anonymous_patient_sessions.sql), [002_auth_email_index.sql](file:///C:/Mini_project/Nutricare/backend/migrations/002_auth_email_index.sql), [003_ai_predictions.sql](file:///C:/Mini_project/Nutricare/backend/migrations/003_ai_predictions.sql)

---

## 2. All 50 Feature Mappings

### A. Food Recommendation (`food_recommendation` – 28 Features)

| # | ML Feature | Category | Source / Gap |
| :---: | :--- | :--- | :--- |
| 1 | `age` | 1. Available directly | `HealthSurvey.age` |
| 2 | `gender` | 1. Available directly | `HealthSurvey.gender` |
| 3 | `activity_level` | 1. Available directly | `HealthSurvey.activity_level` |
| 4 | `dietary_restrictions` | 1. Available directly | `DietSurvey.dietary_restrictions` |
| 5 | `allergies` | 1. Available directly | `DietSurvey.allergies` |
| 6 | `calculated_bmi` | 2. Calculated from verified records | `weight_kg / ((height_cm / 100) ** 2)` via `calculate_bmi()` |
| 7 | `recorded_condition_count` | 2. Calculated from verified records | `extract_condition_flags(HealthSurvey.diagnosed_conditions)` |
| 8 | `condition_status_unknown` | 2. Calculated from verified records | `1` if `diagnosed_conditions is None`, else `0` |
| 9–19 | `has_hypertension`, `has_type2_diabetes`, `has_high_cholesterol`, `has_prediabetes`, `has_anemia`, `has_obesity`, `has_lactose_intolerance`, `has_pcos`, `has_ibs`, `has_thyroid`, `has_gluten_intolerance` | 2. Calculated from verified records | Derived via `extract_condition_flags(HealthSurvey.diagnosed_conditions)` |
| 20 | `fitness_goal` | 3. Requires additional patient input | **Missing** from `users`, `health_surveys`, `diet_surveys` |
| 21 | `cuisine_preferences` | 3. Requires additional patient input | **Missing** from `users`, `health_surveys`, `diet_surveys` |
| 22 | `dish_name` | 4. Requires candidate food info | **Missing** (candidate meal/dish at recommendation time) |
| 23 | `cuisine_type` | 4. Requires candidate food info | **Missing** (candidate dish metadata) |
| 24 | `hour_sin` | 5. Requires time / context | **Missing** (cyclical hour encoding at request/meal time) |
| 25 | `hour_cos` | 5. Requires time / context | **Missing** (cyclical hour encoding at request/meal time) |
| 26 | `context_time_of_day` | 5. Requires time / context | **Missing** (e.g., breakfast/lunch/dinner/snack context) |
| 27 | `context_day` | 5. Requires time / context | **Missing** (day-of-week context) |
| 28 | `context_season` | 5. Requires time / context | **Missing** (season context) |

**Summary (Food – 28):** `5` directly available, `14` calculated from verified survey records, `2` missing patient profile/goal fields, `2` missing candidate food fields, `5` missing time/context fields.

---

### B. Dietary Compliance (`dietary_compliance` – 8 Features)

Existing `DietSurvey` stores point-in-time meal examples (`breakfast`, `lunch`, `dinner`, `snacks`) and general `food_consumption` frequencies — **it does not store weekly food consumption or compliance history**.

| # | ML Feature | Status | Notes / Gap |
| :---: | :--- | :--- | :--- |
| 1 | `health_compliance_rate` | **Missing** | Requires weekly compliance logging table |
| 2 | `previous_week_compliance` | **Missing** | Requires prior week compliance record |
| 3 | `weekly_compliance_change` | **Missing** | Requires `current - previous_week` compliance |
| 4 | `compliance_rolling_3weeks` | **Missing** | Requires at least 3 weeks of historical logs |
| 5 | `compliance_rolling_4weeks` | **Missing** | Requires at least 4 weeks of historical logs |
| 6 | `compliance_std_4weeks` | **Missing** | Requires 4-week rolling standard deviation |
| 7 | `month` | **Missing / Context** | Calendar month (cannot construct model input alone without history) |
| 8 | `week_of_year` | **Missing / Context** | ISO week number (cannot construct model input alone without history) |

**Result:** `0` of `8` features can be derived from current PostgreSQL tables alone; `build_compliance_features()` raises `FeatureValidationError` (`422`) rather than fabricating history.

---

### C. Health Trend (`health_trend` – 14 Features)

Existing `HealthSurvey` stores point-in-time anthropometric/clinical fields (`height_cm`, `weight_kg`, `diagnosed_conditions`, etc.). **No quarterly health snapshot or clinical severity/nutritional gap history table exists.**

| # | ML Feature | Status | Notes / Gap |
| :---: | :--- | :--- | :--- |
| 1 | `current_bmi` | **Available (Calculated)** | `calculate_bmi(HealthSurvey.height_cm, HealthSurvey.weight_kg)` |
| 2 | `bmi_change` | **Missing** | Requires previous BMI snapshot |
| 3 | `condition_severity_change` | **Missing** | Requires longitudinal clinical severity scoring |
| 4 | `nutritional_gap_score` | **Missing** | Requires longitudinal nutrient intake vs. target scoring |
| 5 | `compliance_rate` | **Missing** | Requires quarterly compliance aggregation |
| 6 | `compliance_improvement` | **Missing** | Requires quarterly compliance delta |
| 7 | `previous_quarter_bmi` | **Missing** | Requires prior quarter snapshot |
| 8 | `previous_quarter_compliance` | **Missing** | Requires prior quarter compliance |
| 9 | `quarterly_bmi_difference` | **Missing** | Requires `current_bmi - previous_quarter_bmi` |
| 10 | `quarterly_compliance_difference` | **Missing** | Requires `compliance_rate - previous_quarter_compliance` |
| 11 | `bmi_rolling_2quarters` | **Missing** | Requires 2-quarter rolling BMI mean |
| 12 | `compliance_rolling_2quarters` | **Missing** | Requires 2-quarter rolling compliance mean |
| 13 | `quarter` | **Missing** | Calendar/observation quarter identifier |
| 14 | `health_trend` | **Missing** | Historical/baseline trend label (also requires ML training repo definition) |

**Result:** `1` of `14` features (`current_bmi`) is derivable from current PostgreSQL records; `13` require quarterly historical data structures and verified formulas. `build_health_features()` raises `FeatureValidationError` (`422`).

---

## 3. Existing Historical Data Structures

Inspected all models in `backend/app/models/`:
- `User` (`users`)
- `Doctor` (`doctors`)
- `DoctorPatientAssignment` (`doctor_patient_assignments`)
- `PatientSession` (`patient_sessions`)
- `HealthSurvey` (`health_surveys`)
- `DietSurvey` (`diet_surveys`)
- `AiPrediction` (`ai_predictions`)

**Finding:** None of the existing tables store weekly dietary compliance logs, candidate dish/context logs, or quarterly health trend snapshots.

---

## 4. Proposed Database Additions (Design Only — Not Created or Executed)

To support real-patient feature assembly in a future phase without altering existing tables or data:

1. **`patient_preferences` (or nullable columns on `diet_surveys` / `health_surveys`)**
   - `fitness_goal VARCHAR(100) NULL`
   - `cuisine_preferences TEXT[] NULL`
2. **`weekly_compliance_logs`**
   - `id UUID PRIMARY KEY DEFAULT gen_random_uuid()`
   - `patient_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`
   - `year SMALLINT NOT NULL`, `week_of_year SMALLINT NOT NULL`, `month SMALLINT NOT NULL`
   - `health_compliance_rate DOUBLE PRECISION NOT NULL`
   - `recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`
   - Unique index on `(patient_id, year, week_of_year)`
3. **`quarterly_health_snapshots`**
   - `id UUID PRIMARY KEY DEFAULT gen_random_uuid()`
   - `patient_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`
   - `year SMALLINT NOT NULL`, `quarter SMALLINT NOT NULL`
   - `bmi DOUBLE PRECISION NOT NULL`, `compliance_rate DOUBLE PRECISION NULL`
   - `condition_severity_score DOUBLE PRECISION NULL`, `nutritional_gap_score DOUBLE PRECISION NULL`
   - `health_trend VARCHAR(50) NULL`
   - `recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`
   - Unique index on `(patient_id, year, quarter)`

---

## 5. Prediction Persistence Verification

Verified in [ai_prediction.py](file:///C:/Mini_project/Nutricare/backend/app/routers/ai_prediction.py):
- **Patient Ownership:** `_resolve_target_patient_id()` enforces that patients can only predict for themselves (`403` otherwise), approved doctors only for actively assigned patients (`403` otherwise), and unauthenticated requests return `401`.
- **Safety & Synthetic Data Gate:** `_enforce_research_safety()` checks `ML_RESEARCH_INFERENCE_ENABLED` and live `/safety` `research_predictions_enabled`; real patient survey forwarding to `synthetic_data=true` endpoints is blocked with `422`.
- **Transaction Handling:** `db.add(AiPrediction(...))` and `db.commit()` run **only after** `ml_invoker(client, features)` succeeds.
- **Persisted Fields:** `patient_id`, `model_name`, `model_version`, `input_snapshot`, `prediction_result`, `prediction_status="success"`, `execution_time`.
- **Failure Behavior:** On `503` (disabled/unavailable), `504` (timeout), `502` (ML auth/HTTP/JSON error), or `422` (validation error), `HTTPException` is raised before `db.add()`, leaving `ai_predictions` untouched.

---

## 6. Tests & Results

Added numeric type checks in [feature_engineering.py](file:///C:/Mini_project/Nutricare/backend/app/services/feature_engineering.py) and expanded [test_ai_prediction.py](file:///C:/Mini_project/Nutricare/backend/tests/test_ai_prediction.py) (`test_valid_feature_construction_and_invalid_feature_types`) covering:
- Valid feature construction (`calculate_bmi`, `extract_condition_flags`, `build_food_features`, `build_compliance_features`, `build_health_features`, `build_all_features`)
- Missing required fields (`422`)
- Invalid feature types (`422` for `dietary_compliance` and `health_trend` numeric type mismatches, plus invalid categorical/binary values)
- Missing weekly history (`FeatureValidationError`)
- Missing quarterly history (`FeatureValidationError`)
- Patient ownership (`401` / `403`)
- Zero database persistence after inference failures

Executed `.\venv\Scripts\python.exe -m pytest -v` in `C:\Mini_project\Nutricare\backend`:
- **84 passed, 0 failed** (1 unrelated Starlette `BlockingPortal` deprecation warning).

---

## 7. Remaining Blockers

1. **Joblib metadata extraction:** `encoder.categories_`, `SimpleImputer` strategies/statistics, numeric ranges/units, and target class meanings (`classes: [0, 1]` and `[0, 1, 2]`) still require extraction in the ML training repository.
2. **Missing historical & context data:** Real-patient inference cannot proceed until `fitness_goal`, `cuisine_preferences`, candidate dish/context inputs, `weekly_compliance_logs`, and `quarterly_health_snapshots` are designed, approved, and populated.
3. **Research inference gate:** `ML_RESEARCH_INFERENCE_ENABLED=false` and external `/safety` `research_predictions_enabled=false` remain closed until live synthetic-data testing is explicitly authorized.
