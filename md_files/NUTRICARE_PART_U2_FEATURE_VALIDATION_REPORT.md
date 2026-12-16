# NutriCare AI – Part U2: Feature Validation Alignment Report

## 1. Files Modified
- `backend/app/services/feature_engineering.py`
- `backend/tests/test_ai_prediction.py`

> No `.joblib` model files, ML safety settings, authentication flows, database schemas, or unrelated APIs/Android screens were modified. `ML_RESEARCH_INFERENCE_ENABLED` remains `false`.

---

## 2. Exact Validation Rules Implemented (Aligned with `backend/reports/deployment/ml_api_reference/prediction.py`)

### A. Categorical Validation (`_validate_categorical_value`)
- Rejects non-string or blank values with `FeatureValidationError` (HTTP `422`).
- Rejects case-sensitive mismatches against `complete_categorical_values.json` (`accepted_fitted_values`) with HTTP `422` without silently rewriting.
- **Resolved Mismatch:** Removed the `handle_unknown == "ignore"` bypass; unknown categories not present in `accepted_fitted_values` are now strictly rejected with HTTP `422`, matching `prediction.py`'s `prepare_input()` (`Unknown category`).

### B. Nullable Numeric Behavior (`NULLABLE_NUMERIC_FEATURES` & `has_*`)
- `None` (JSON `null`) is preserved verbatim (never coerced to `0` or another default) so `prediction.py` converts it to `np.nan` and the pipeline's embedded `SimpleImputer(strategy="median", add_indicator=True)` applies verified training medians.
- Non-nullable numeric features and all categorical features reject `None` with HTTP `422` (`'<field>' cannot be null`).

### C. Missing Diagnosed Conditions (`extract_condition_flags`)
- When `diagnosed_conditions is None`, `extract_condition_flags()` now returns:
  - `recorded_condition_count`: `None` (matching `feature_units_and_ranges.json`: `44,932` missing training values, `minimum: 1.0`, `median: 2.0`, and `prediction.py`'s `NULLABLE_NUMERIC_FEATURES`).
  - `condition_status_unknown`: `1`
  - `has_*`: `0`
- When `diagnosed_conditions` is explicitly provided (e.g., `["None"]`), `recorded_condition_count` is `0` and `condition_status_unknown` is `0`.

### D. Numeric Type & Finiteness Checks (`_validate_numeric_value`)
- Rejects `bool` and non-`int`/`float` types with HTTP `422`.
- Converts to `float` and rejects non-finite values (`NaN`, `inf`, `-inf`) with HTTP `422`.
- Preserves exact 50 feature names, ordering (`FOOD_FEATURE_NAMES` 28, `COMPLIANCE_FEATURE_NAMES` 8, `HEALTH_FEATURE_NAMES` 14), and `MLClient` request wrappers.

---

## 3. Mapping of All 12 `NULLABLE_NUMERIC_FEATURES`

| # | Model | Feature Name | Source / Meaning | Null Handling |
|---|---|---|---|---|
| 1 | `food_recommendation` | `recorded_condition_count` | Missing diagnosed conditions (`diagnosed_conditions is None`) | `None` -> `np.nan` -> median `2.0` + indicator |
| 2 | `dietary_compliance` | `previous_week_compliance` | Missing prior consecutive week | `None` -> `np.nan` -> median `0.783` + indicator |
| 3 | `dietary_compliance` | `weekly_compliance_change` | Missing prior week delta | `None` -> `np.nan` -> median `0.0` + indicator |
| 4 | `dietary_compliance` | `compliance_rolling_3weeks` | `< 3` consecutive weeks | `None` -> `np.nan` -> median `0.775` + indicator |
| 5 | `dietary_compliance` | `compliance_rolling_4weeks` | `< 4` consecutive weeks | `None` -> `np.nan` -> median `0.7765` + indicator |
| 6 | `dietary_compliance` | `compliance_std_4weeks` | `< 4` consecutive weeks | `None` -> `np.nan` -> median `0.0884...` + indicator |
| 7 | `health_trend` | `previous_quarter_bmi` | Missing prior consecutive quarter | `None` -> `np.nan` -> pipeline median imputer |
| 8 | `health_trend` | `previous_quarter_compliance` | Missing prior consecutive quarter | `None` -> `np.nan` -> pipeline median imputer |
| 9 | `health_trend` | `quarterly_bmi_difference` | Missing prior quarter BMI delta | `None` -> `np.nan` -> pipeline median imputer |
| 10 | `health_trend` | `quarterly_compliance_difference` | Missing prior quarter compliance delta | `None` -> `np.nan` -> pipeline median imputer |
| 11 | `health_trend` | `bmi_rolling_2quarters` | `< 2` consecutive quarters | `None` -> `np.nan` -> pipeline median imputer |
| 12 | `health_trend` | `compliance_rolling_2quarters` | `< 2` consecutive quarters | `None` -> `np.nan` -> pipeline median imputer |

*(Additionally, `has_*` binary flags support `None` in `prediction.py` and are permitted in `_is_nullable_numeric()`.)*

---

## 4. Numeric Range, Integer & Positive Constraints Verified

- **`NUMERIC_RANGES`:**
  - Food: `recorded_condition_count` `(0, 11)`, `condition_status_unknown` `(0, 1)`, `hour_sin` `(-1, 1)`, `hour_cos` `(-1, 1)`
  - Compliance: `health_compliance_rate` `(0, 1)`, `previous_week_compliance` `(0, 1)`, `weekly_compliance_change` `(-1, 1)`, `compliance_rolling_3weeks` `(0, 1)`, `compliance_rolling_4weeks` `(0, 1)`, `compliance_std_4weeks` `(0, 1)`, `month` `(1, 12)`, `week_of_year` `(1, 53)`
  - Health: `compliance_rate` `(0, 1)`, `previous_quarter_compliance` `(0, 1)`, `quarterly_compliance_difference` `(-1, 1)`, `compliance_rolling_2quarters` `(0, 1)`, `quarter` `(1, 4)`
- **`INTEGER_FEATURES` (`number.is_integer()`):** `recorded_condition_count`, `condition_status_unknown`, `month`, `week_of_year`, `quarter`
- **`POSITIVE_FEATURES` (`> 0`):** `age`, `calculated_bmi`, `current_bmi`, `previous_quarter_bmi`, `bmi_rolling_2quarters`
- **Binary `has_*` indicators:** `0` or `1`

---

## 5. Tests Added & Updated (`backend/tests/test_ai_prediction.py`)
- Updated `test_categorical_metadata_validation_casing_unknowns_and_types` to assert HTTP `422` (`Unknown category`) for unknown categories on both Food (`cuisine_type="mediterranean"`) and Health (`health_trend="rapidly_improving"`).
- Added `test_nullable_numeric_features_and_missing_condition_history` verifying `extract_condition_flags(None)` and all 12 `NULLABLE_NUMERIC_FEATURES` as `None` across `/api/ai/research/predict/all` (50-feature combined payload).
- Added `test_numeric_ranges_integer_and_positive_constraints` verifying `NUMERIC_RANGES`, `INTEGER_FEATURES`, `POSITIVE_FEATURES`, and `has_*` binary constraints across all 3 models.

---

## 6. Test Results
Executed `.\venv\Scripts\python.exe -m pytest -v` in `C:\Mini_project\Nutricare\backend`:
- **Result:** **98 passed, 0 failed, 1 warning in 30.30s**

---

## 7. Remaining Limitations
- Upstream formulas for 8 historical/derived features (`health_compliance_rate` and 7 `health_trend` features) remain unavailable, so live patient survey-to-ML inference remains blocked.
- `health_trend` target leakage audit remains **UNRESOLVED** (`full_leakage_clearance: false`).
- External Render ML server `research_predictions_enabled` remains `false`; live `200` cloud prediction responses have not yet been executed.
- Clinical deployment remains **NOT APPROVED** (`clinical_validation: false`).
