# 09 - ML Integration Tests

- **Status**: `PASS` (with documented clinical safety locks & target-leakage warning)
- **ML Service Endpoint**: `http://127.0.0.1:8020`
- **Backend Proxy**: `http://127.0.0.1:8011/api/ml/*`

## Trained Models Verified
1. **Model 1 (`food_recommendation`)**: LightGBM, classification, `28` input features, `LOADED`. Predicts synthetic food ordering likelihood (not nutritional suitability).
2. **Model 2 (`dietary_compliance`)**: LightGBM, regression, `8` input features, `LOADED`. Experimental weekly dietary compliance estimate.
3. **Model 3 (`health_trend`)**: XGBoost, classification, `14` input features, `LOADED`. **Warning**: Feature metadata includes `health_trend` as an input feature (suspected target leakage; not diagnostic).

## Verification Results
- `GET /api/ml/status` -> `200 OK` (`total_models: 3, loaded_models: 3, clinical_use_allowed: false, live_patient_ml_predictions_allowed: false`)
- `GET /api/ml/models/{model_name}` -> `200 OK` for all 3 models
- Input validation -> `422` on unknown category (`fitness_goal`, `activity_level`) or missing features
- `POST /api/ml/research/predict/all` (`synthetic_data: true`) -> `200 OK` (`clinical_use_allowed: false`, `patient_consumption_allowed: false`)
- Recommendation Engine (`GET /recommendation/health`) -> `200 OK` (`status: READY`, `clinical_use_allowed: false`, `research_mode: true`)
- Physical Mobile UI (`14_ai_prediction.png`) -> Displays `HEALTHY`, `3/3` loaded models, `RESEARCH_ONLY`, and clinical safety disclaimer.
