# NutriCare AI – Part H: Numeric Metadata and Feature Mapping Audit Report

**Project:** `C:\Mini_project\Nutricare`  
**Backend:** `C:\Mini_project\Nutricare\backend`  
**Audit Date:** 2026-12-14  
**Safety Status:** `ML_RESEARCH_INFERENCE_ENABLED=false` (unchanged; no live prediction requests made; no trained models modified)

---

## 1. All Numeric Features (38 of 50 Total Features)

From [complete_categorical_values.json](file:///C:/Mini_project/Nutricare/backend/complete_categorical_values.json) and [feature_engineering.py](file:///C:/Mini_project/Nutricare/backend/app/services/feature_engineering.py), **12** of the 50 features are categorical (`11` in `food_recommendation`, `0` in `dietary_compliance`, `1` in `health_trend`), and the remaining **38** are numeric/binary:

### A. `food_recommendation` (17 Numeric Features / 28 Total)

| Feature | Type | Source DB Field | Unit | Formula | Expected Range | Measured / Derived |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `age` | `int` | `HealthSurvey.age` | years | Direct | `1..120` (in `HealthSurveyCreate`); ML range `UNVERIFIED` | Directly measured |
| `calculated_bmi` | `float` | `HealthSurvey.height_cm`, `weight_kg` | $\text{kg/m}^2$ | `round(weight_kg / ((height_cm / 100) ** 2), 2)` | `> 0` (`UNVERIFIED` upper/lower clip) | Derived |
| `recorded_condition_count` | `int` | `HealthSurvey.diagnosed_conditions` | count | Count of non-empty entries excluding `"none"` | `>= 0` (`UNVERIFIED` max) | Derived |
| `condition_status_unknown` | `int` (`0`/`1`) | `HealthSurvey.diagnosed_conditions` | binary | `1` if `diagnosed_conditions is None`, else `0` | `{0, 1}` | Derived |
| `has_hypertension`, `has_type2_diabetes`, `has_high_cholesterol`, `has_prediabetes`, `has_anemia`, `has_obesity`, `has_lactose_intolerance`, `has_pcos`, `has_ibs`, `has_thyroid`, `has_gluten_intolerance` (11 flags) | `int` (`0`/`1`) | `HealthSurvey.diagnosed_conditions` | binary | Substring alias match in normalized `diagnosed_conditions` | `{0, 1}` | Derived |
| `hour_sin` | `float` | None (`UNVERIFIED`) | radians (`UNVERIFIED`) | `UNVERIFIED` | `[-1.0, 1.0]` (`UNVERIFIED`) | Derived (missing context) |
| `hour_cos` | `float` | None (`UNVERIFIED`) | radians (`UNVERIFIED`) | `UNVERIFIED` | `[-1.0, 1.0]` (`UNVERIFIED`) | Derived (missing context) |

### B. `dietary_compliance` (8 Numeric Features / 8 Total)

| Feature | Type | Source DB Field | Unit | Formula | Expected Range | Measured / Derived |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `health_compliance_rate` | `float` (`UNVERIFIED`) | None (missing weekly log) | `UNVERIFIED` (`0–1` vs `0–100`) | `UNVERIFIED` | `UNVERIFIED` | Derived (missing) |
| `previous_week_compliance` | `float` (`UNVERIFIED`) | None | `UNVERIFIED` | `UNVERIFIED` | `UNVERIFIED` | Historical (missing) |
| `weekly_compliance_change` | `float` (`UNVERIFIED`) | None | `UNVERIFIED` | `UNVERIFIED` | `UNVERIFIED` | Derived (missing) |
| `compliance_rolling_3weeks` | `float` (`UNVERIFIED`) | None | `UNVERIFIED` | `UNVERIFIED` | `UNVERIFIED` | Derived (missing) |
| `compliance_rolling_4weeks` | `float` (`UNVERIFIED`) | None | `UNVERIFIED` | `UNVERIFIED` | `UNVERIFIED` | Derived (missing) |
| `compliance_std_4weeks` | `float` (`UNVERIFIED`) | None | `UNVERIFIED` | `UNVERIFIED` (`ddof=0` vs `ddof=1`) | `UNVERIFIED` | Derived (missing) |
| `month` | `int` (`UNVERIFIED`) | None | calendar month | `UNVERIFIED` (`1–12` vs `0–11`) | `UNVERIFIED` | Context (missing) |
| `week_of_year` | `int` (`UNVERIFIED`) | None | ISO week | `UNVERIFIED` (`1–52/53`) | `UNVERIFIED` | Context (missing) |

### C. `health_trend` (13 Numeric Features / 14 Total; `health_trend` is Categorical)

| Feature | Type | Source DB Field | Unit | Formula | Expected Range | Measured / Derived |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `current_bmi` | `float` | `HealthSurvey.height_cm`, `weight_kg` | $\text{kg/m}^2$ | `calculate_bmi()` | `> 0` (`UNVERIFIED` bounds) | Derived |
| `bmi_change` | `float` (`UNVERIFIED`) | None (missing quarterly history) | $\text{kg/m}^2$ (`UNVERIFIED`) | `UNVERIFIED` | `UNVERIFIED` | Derived (missing) |
| `condition_severity_change` | `float` (`UNVERIFIED`) | None | `UNVERIFIED` | `UNVERIFIED` | `UNVERIFIED` | Derived (missing) |
| `nutritional_gap_score` | `float` (`UNVERIFIED`) | None | `UNVERIFIED` | `UNVERIFIED` | `UNVERIFIED` | Derived (missing) |
| `compliance_rate` | `float` (`UNVERIFIED`) | None | `UNVERIFIED` | `UNVERIFIED` | `UNVERIFIED` | Derived (missing) |
| `compliance_improvement` | `float` (`UNVERIFIED`) | None | `UNVERIFIED` | `UNVERIFIED` | `UNVERIFIED` | Derived (missing) |
| `previous_quarter_bmi` | `float` (`UNVERIFIED`) | None | $\text{kg/m}^2$ (`UNVERIFIED`) | `UNVERIFIED` | `UNVERIFIED` | Historical (missing) |
| `previous_quarter_compliance` | `float` (`UNVERIFIED`) | None | `UNVERIFIED` | `UNVERIFIED` | `UNVERIFIED` | Historical (missing) |
| `quarterly_bmi_difference` | `float` (`UNVERIFIED`) | None | $\text{kg/m}^2$ (`UNVERIFIED`) | `UNVERIFIED` | `UNVERIFIED` | Derived (missing) |
| `quarterly_compliance_difference` | `float` (`UNVERIFIED`) | None | `UNVERIFIED` | `UNVERIFIED` | `UNVERIFIED` | Derived (missing) |
| `bmi_rolling_2quarters` | `float` (`UNVERIFIED`) | None | $\text{kg/m}^2$ (`UNVERIFIED`) | `UNVERIFIED` | `UNVERIFIED` | Derived (missing) |
| `compliance_rolling_2quarters` | `float` (`UNVERIFIED`) | None | `UNVERIFIED` | `UNVERIFIED` | `UNVERIFIED` | Derived (missing) |
| `quarter` | `int` (`UNVERIFIED`) | None | quarter index | `UNVERIFIED` (`1–4` vs `YYYYQ#`) | `UNVERIFIED` | Context (missing) |

---

## 2. Current Backend Source Mappings

Inspected in [feature_engineering.py](file:///C:/Mini_project/Nutricare/backend/app/services/feature_engineering.py):
- `calculate_bmi(height_cm, weight_kg)`: Validates `height_cm > 0` and `weight_kg > 0`, computes `round(float(weight_kg) / ((float(height_cm) / 100.0) ** 2), 2)`.
- `extract_condition_flags(diagnosed_conditions)`: Handles `None` (`condition_status_unknown=1`, `recorded_condition_count=0`, all 11 `has_*` flags `0`), otherwise normalizes strings, excludes `"none"`, counts remaining items, and sets each `has_*` flag to `0` or `1`.
- `build_food_features(health_survey, diet_survey, extra_features)`: Populates `age`, `calculated_bmi`, condition flags, `gender`, `activity_level`, `dietary_restrictions`, `allergies`, merges `extra_features`, and raises `FeatureValidationError` (`422`) if any of the 28 features is missing.
- `build_compliance_features(health_survey, diet_survey, extra_features)`: Requires surveys and `extra_features` covering all 8 weekly features; raises `FeatureValidationError` when weekly history is missing.
- `build_health_features(health_survey, diet_survey, extra_features)`: Computes `current_bmi` and requires `extra_features` covering the remaining 13 features; raises `FeatureValidationError` when quarterly history is missing.
- `build_all_features(...)`: Composes `food`, `compliance`, and `health` via the three builders above.

---

## 3. Verified vs. Unknown Formulas & Ranges

- **Verified in backend:**
  - `calculated_bmi` / `current_bmi` formula: $\text{weight\_kg} / (\text{height\_cm} / 100)^2$.
  - `HealthSurveyCreate` schema bounds: `age` (`1..120`), `height_cm` (`40.0..250.0`), `weight_kg` (`10.0..300.0`), `waist_cm` (`20.0..200.0`).
- **Unknown (`UNVERIFIED`):**
  - `hour_sin` / `hour_cos` divisor (24-hour cycle vs. active hours `7..23`), `health_compliance_rate` formula and scale (`0..1` vs `0..100`), `compliance_std_4weeks` (`ddof=0` vs `ddof=1`), `condition_severity_change`, `nutritional_gap_score`, `bmi_change` vs `quarterly_bmi_difference`, `compliance_improvement` vs `quarterly_compliance_difference`, `month`/`week_of_year`/`quarter` indexing.

---

## 4. Imputer & Preprocessing Metadata

No numeric preprocessing metadata file was found in `C:\Mini_project\Nutricare` (only `ml_openapi.json` and `complete_categorical_values.json` exist). The following **must be obtained from the ML teammate / training repository**:
- `SimpleImputer.strategy` and `SimpleImputer.statistics_` for each numeric feature in all 3 pipelines.
- Any numeric scaling/transformation steps (`StandardScaler`, `MinMaxScaler`, `RobustScaler`, log transforms).
- Exact training-time dtypes (`int64`, `float64`, `bool`).

---

## 5. Contract Mismatches & Risks

1. **Potential Feature Leakage (`health_trend`):** `health_trend` (`['declining', 'improving', 'stable']`) is listed as an **input feature** to the `health_trend` classifier (`classes: [0, 1, 2]`). Confirm whether it represents the *prior* quarter's trend or target leakage.
2. **Condition Flag Coverage:** `extract_condition_flags` inspects `HealthSurvey.diagnosed_conditions` only (not `other_conditions`) and uses alias substring matching; unmapped free-text conditions are not captured in the 11 `has_*` flags.
3. **BMI Precision:** `calculate_bmi()` rounds to 2 decimal places; training-time rounding precision is `UNVERIFIED`.
4. **Missing Historical & Context Inputs:** 8/8 compliance features, 13/14 health trend features, and `hour_sin`/`hour_cos` have no backing database columns yet.

---

## 6. Test Results

Added `test_numeric_validation_nulls_types_and_documented_boundaries` in [test_ai_prediction.py](file:///C:/Mini_project/Nutricare/backend/tests/test_ai_prediction.py) and ran `.\venv\Scripts\python.exe -m pytest -v`:
- **86 passed, 0 failed** (1 unrelated Starlette `BlockingPortal` deprecation warning), verifying:
  - Valid numeric values (`200`)
  - Invalid numeric types (`bool` and `str` rejected with `422`)
  - Null (`None`) numeric values across all 3 models (`422`)
  - Missing required historical features (`FeatureValidationError` / `422`)
  - Documented boundary checks (`calculate_bmi(<=0)` -> `FeatureValidationError`, `age=0` and `calculated_bmi=0` -> `422`)

---

## 7. Questions for the ML Developer

1. Export numeric `SimpleImputer.strategy`, `SimpleImputer.statistics_`, and any scaler parameters from the 3 `.joblib` pipelines.
2. Confirm units/ranges for all compliance features (`0.0–1.0` vs `0–100`) and `compliance_std_4weeks` (`ddof=0` vs `ddof=1`).
3. Confirm `hour_sin`/`hour_cos` formula (`2 * pi * hour / 24`?), `month` (`1–12`), `week_of_year` (`1–53`), and `quarter` (`1–4` vs `YYYYQ#`).
4. Confirm exact formulas for `condition_severity_change`, `nutritional_gap_score`, `bmi_change` vs `quarterly_bmi_difference`, and `compliance_improvement` vs `quarterly_compliance_difference`.
5. Clarify whether `health_trend` as an input feature to `health_trend` is the *previous* quarter's label or unintended leakage, and provide target class mappings for `[0, 1]` and `[0, 1, 2]`.
