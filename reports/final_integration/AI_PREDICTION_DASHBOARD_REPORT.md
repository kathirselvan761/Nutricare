# NutriCare AI — AI Prediction Dashboard & 50-Feature Audit Report

- **Date**: 2026-12-23
- **Device**: Nothing Phone (3a) Lite (`A001T`, serial `00257665J003095`)
- **ML Service Endpoint**: `http://127.0.0.1:8020` (actual port; `3/3` models loaded, `50` input features)
- **Main Backend Endpoint**: `http://127.0.0.1:8011` (`200 {"status":"healthy","database":"connected"}`)
- **Safety Locks Preserved**: `clinical_use_allowed = false`, `live_patient_ml_predictions_allowed = false`, `ENABLE_RESEARCH_PREDICTIONS = false`, `ALLOW_SYNTHETIC_ML_RESEARCH_PROXY = false`

## Model Verification Summary
| Model | Algorithm | Task | Features | Status | Key Readiness Blocker |
|---|---|---|---|---|---|
| `food_recommendation` | LightGBM | classification | 28 | `LOADED` | Ordering preference probability only — **not** medical suitability |
| `dietary_compliance` | LightGBM | regression | 8 | `LOADED` | Requires multi-week rolling compliance history not yet populated |
| `health_trend` | XGBoost | classification | 14 | `LOADED` | **CRITICAL**: input feature #14 is `'health_trend'` (target leakage review required!) |

## All 50 Input Features Audited
### Model 1 — `food_recommendation` (28 features)
`age`, `calculated_bmi`, `recorded_condition_count`, `condition_status_unknown`, `has_hypertension`, `has_type2_diabetes`, `has_high_cholesterol`, `has_prediabetes`, `has_anemia`, `has_obesity`, `has_lactose_intolerance`, `has_pcos`, `has_ibs`, `has_thyroid`, `has_gluten_intolerance`, `hour_sin`, `hour_cos`, `gender`, `activity_level`, `fitness_goal`, `dietary_restrictions`, `allergies`, `cuisine_preferences`, `dish_name`, `cuisine_type`, `context_time_of_day`, `context_day`, `context_season`.

- **Available from surveys/profile**: `age`, `calculated_bmi`, `gender`, `activity_level`, `dietary_restrictions`, `allergies`, `cuisine_preferences`, diagnosed condition flags (`has_*`).
- **Missing / context-dependent**: `hour_sin`, `hour_cos`, `dish_name`, `cuisine_type`, `context_time_of_day`, `context_day`, `context_season`, `condition_status_unknown`, `fitness_goal`.

### Model 2 — `dietary_compliance` (8 features)
`health_compliance_rate`, `previous_week_compliance`, `weekly_compliance_change`, `compliance_rolling_3weeks`, `compliance_rolling_4weeks`, `compliance_std_4weeks`, `month`, `week_of_year`.

- **Available**: `month`, `week_of_year` (derived from date).
- **Missing for real patients**: multi-week compliance history (`previous_week_compliance`, `compliance_rolling_3weeks`, `compliance_rolling_4weeks`, `compliance_std_4weeks`, `weekly_compliance_change`, `health_compliance_rate`).

### Model 3 — `health_trend` (14 features)
`current_bmi`, `bmi_change`, `condition_severity_change`, `nutritional_gap_score`, `compliance_rate`, `compliance_improvement`, `previous_quarter_bmi`, `previous_quarter_compliance`, `quarterly_bmi_difference`, `quarterly_compliance_difference`, `bmi_rolling_2quarters`, `compliance_rolling_2quarters`, `quarter`, **`health_trend`**.

- **Available**: `current_bmi` (from latest health survey), `quarter` (from date).
- **Missing / blocker**: quarterly snapshot history + **target leakage blocker (`health_trend` input column must be audited/removed in retraining before real patient inference)**.

## Files Created & Modified
- **Created**: `app/src/main/java/com/example/nutricare/ui/dashboard/AIPredictionScreen.kt`
- **Modified**:
  - `app/src/main/java/com/example/nutricare/ui/dashboard/DashboardScreen.kt` (`AI Predictions` card)
  - `app/src/main/java/com/example/nutricare/navigation/AppNavigation.kt` (`AI_PREDICTIONS` route)
  - `app/src/main/java/com/example/nutricare/ui/doctor/DoctorPatientDetailsScreen.kt` (`Patient AI Insights (Research-Gated)` card)
