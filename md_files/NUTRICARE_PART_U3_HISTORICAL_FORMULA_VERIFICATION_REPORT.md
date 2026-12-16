# NutriCare AI – Part U3: Historical Feature Formula Verification Report

## 1. Scope & Sources Inspected
- `backend/app/services/feature_engineering.py`
- `backend/app/models/historical.py` & `backend/app/routers/historical.py`
- `backend/reports/deployment/feature_engineering/feature_formula_summary.json`
- `backend/reports/deployment/feature_engineering/historical_feature_calculations.json`
- `backend/reports/deployment/feature_engineering/feature_availability_rules.json`
- `backend/reports/deployment/feature_engineering/feature_units_and_ranges.json`
- `backend/reports/deployment/training_evidence/10_prepare_weekly_nutrition.py`
- `backend/reports/deployment/training_evidence/11_prepare_health_outcomes.py`
- `backend/reports/deployment/training_evidence/14_compliance_feature_engineering.py`
- `backend/reports/deployment/training_evidence/15_health_feature_engineering.py`
- `backend/reports/deployment/training_evidence/51_extract_feature_formulas.py`

> No backend code, ML models, feature contracts, or database tables were modified. `ML_RESEARCH_INFERENCE_ENABLED` remains `false`.

---

## 2. Verification of the Eight Unresolved Features

Inspection of `10_prepare_weekly_nutrition.py`, `11_prepare_health_outcomes.py`, `14_compliance_feature_engineering.py`, `15_health_feature_engineering.py`, and `51_extract_feature_formulas.py` confirms that **none of the 8 upstream formulas are defined in the supplied ML training scripts** — all 8 are read as pre-computed columns from cleaned CSVs (`user_weekly_context_cleaned.csv` and `health_outcomes_cleaned.csv`).

| # | Model | Feature | Status | Training Script Evidence |
|---|---|---|---|---|
| 1 | `dietary_compliance` | `health_compliance_rate` | **PARTIALLY VERIFIED** (`TRANSFORMATION_VERIFIED_UPSTREAM_PENDING`) | `14_compliance_feature_engineering.py` (`TARGET = "health_compliance_rate"`): reads existing column from `weekly_nutrition.csv`, filters `[0, 1]`, drops exact duplicates, averages duplicate user-weeks. **Upstream derivation from food logs is missing.** |
| 2 | `health_trend` | `current_bmi` | **PARTIALLY VERIFIED** (`UPSTREAM_FORMULA_UNAVAILABLE` in ML scripts; anthropometric BMI verified in backend) | `15_health_feature_engineering.py` imports `current_bmi` from `health_outcomes_prepared.csv` (non-positive -> `NaN`). Backend `calculate_bmi(height_cm, weight_kg)` computes `kg/m^2` from `HealthSurvey`, but quarterly aggregation rule (latest vs mean) is unverified. |
| 3 | `health_trend` | `bmi_change` | **UNRESOLVED** (`UPSTREAM_FORMULA_UNAVAILABLE`) | `15_health_feature_engineering.py` imports `bmi_change` directly; exact baseline/basis (quarter-over-quarter vs baseline-to-current) is unverified. |
| 4 | `health_trend` | `condition_severity_change` | **UNRESOLVED** (`UPSTREAM_FORMULA_UNAVAILABLE`) | `15_health_feature_engineering.py` imports `condition_severity_change` directly; clinical/synthetic severity scoring rubric is unavailable. |
| 5 | `health_trend` | `nutritional_gap_score` | **UNRESOLVED** (`UPSTREAM_FORMULA_UNAVAILABLE`) | `15_health_feature_engineering.py` imports `nutritional_gap_score` directly; nutrient-RDA gap formula is unavailable. |
| 6 | `health_trend` | `compliance_rate` | **UNRESOLVED** (`UPSTREAM_FORMULA_UNAVAILABLE`) | `15_health_feature_engineering.py` imports `compliance_rate` directly (filtered `[0, 1]`); how weekly `health_compliance_rate` aggregates into quarterly `compliance_rate` is unverified. |
| 7 | `health_trend` | `compliance_improvement` | **UNRESOLVED** (`UPSTREAM_FORMULA_UNAVAILABLE`) | `15_health_feature_engineering.py` imports `compliance_improvement` directly; exact baseline/basis is unverified. |
| 8 | `health_trend` | `health_trend` | **UNRESOLVED** (`UPSTREAM_FORMULA_UNAVAILABLE`) | `15_health_feature_engineering.py` reads `health_trend` (`declining`, `improving`, `stable`) directly from `health_outcomes_prepared.csv`; label-generation criteria are unavailable. |

---

## 3. Verified vs. Unresolved Formula Summary (All 50 Features)
- **Verified (`42` / `50`):** All 28 Food features (`SOURCE_FIELD_MAPPING_VERIFIED` / `SOURCE_TRANSFORMATION_VERIFIED`), 7 derived Compliance features (`previous_week_compliance`, `weekly_compliance_change`, `compliance_rolling_3weeks`, `compliance_rolling_4weeks`, `compliance_std_4weeks` with `ddof=1`, `month`, `week_of_year`), and 7 derived Health features (`previous_quarter_bmi`, `previous_quarter_compliance`, `quarterly_bmi_difference`, `quarterly_compliance_difference`, `bmi_rolling_2quarters`, `compliance_rolling_2quarters`, `quarter`).
- **Partially Verified / Unresolved (`8` / `50`):** The 8 upstream features listed in Section 2 (`all_upstream_formulas_verified: false`).

---

## 4. Historical Data Availability & Minimum Record Requirements

From `historical_feature_calculations.json` and `feature_availability_rules.json`:
- **Weekly Compliance (`dietary_compliance`):**
  - Cutoff: After current week completes (`week_start_date`).
  - Consecutive rule: `consecutive_gap_days = 7` (never connect history across gaps; never mix users).
  - Minimum consecutive weeks for full non-null history: `1` for `health_compliance_rate`, `2` for `previous_week_compliance` / `weekly_compliance_change`, `3` for `compliance_rolling_3weeks`, `4` for `compliance_rolling_4weeks` and `compliance_std_4weeks` (`ddof=1`).
- **Quarterly Health Trend (`health_trend`):**
  - Cutoff: After current quarter completes (`quarter_index = year * 4 + quarter - 1`).
  - Consecutive rule: `consecutive_gap_quarters = 1`.
  - Minimum consecutive quarters for full non-null history: `1` for current-quarter fields, `2` for `previous_quarter_*`, `quarterly_*_difference`, and `*_rolling_2quarters` (`rolling_window=2`, `rolling_min_periods=2`).

---

## 5. Missing-History Handling (Aligned with Part U2)
- Missing historical windows MUST remain `None` (JSON `null`) — never replaced with `0`.
- All 11 weekly/quarterly lag and rolling features (`previous_week_compliance`..`compliance_std_4weeks` and `previous_quarter_bmi`..`compliance_rolling_2quarters`) plus `recorded_condition_count` are in `NULLABLE_NUMERIC_FEATURES` in `feature_engineering.py`, matching `prediction.py` and the pipeline's `SimpleImputer(strategy="median", add_indicator=True)`.

---

## 6. Existing FastAPI Database Models vs. Missing Source Data

Inspecting `backend/app/models/historical.py` and `backend/app/routers/historical.py`:
- **Already Present:**
  - `PatientPreference` (`fitness_goal`, `cuisine_preferences`, `dietary_notes`)
  - `PatientFoodLog` (`food_name`, `cuisine_type`, `meal_category`, `consumed_at`, `quantity_value`, `quantity_unit`, `notes`)
  - `PatientWeeklyCompliance` (all 8 weekly compliance columns, nullable where required)
  - `PatientQuarterlyHealthSnapshot` (all 14 quarterly health columns, nullable where required)
- **Missing Source Data / Computation:**
  - No verified upstream formula exists to compute `health_compliance_rate` from `PatientFoodLog` + surveys.
  - No verified upstream formulas exist to compute `condition_severity_change`, `nutritional_gap_score`, `compliance_rate` (quarterly), `compliance_improvement`, `bmi_change`, or `health_trend` from `HealthSurvey` / `PatientFoodLog` / `PatientWeeklyCompliance`.
  - Consequently, `PatientWeeklyCompliance` and `PatientQuarterlyHealthSnapshot` cannot yet be auto-populated from raw patient logs without inventing clinical/scoring formulas.

---

## 7. Required Backend Changes & Remaining Blockers
- **Required Backend Changes in U3:** **None** (do not implement fabricated scoring formulas).
- **Remaining Blockers:**
  1. Obtain the original upstream dataset-generation formulas/criteria from the ML team for `health_compliance_rate` and the 7 `health_trend` base features (including `health_trend` labeling criteria).
  2. Resolve the `health_trend` target leakage audit (`full_leakage_clearance: false`).
  3. Complete live authorized synthetic inference testing (`POST /predict/*`) once `research_predictions_enabled` is enabled on Render.
