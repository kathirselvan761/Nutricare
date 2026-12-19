# ML Models & Research-Only Gateway Report

- Three trained joblib models loaded on `8020`: `food_recommendation` (28 features), `dietary_compliance` (8 features), `health_trend` (14 features) = 50 total input feature slots.
- Hash Integrity (`verify_model_integrity.py`): **PASS**, `model_retraining = false`, `model_artifacts_modified = false`.
- Research gateway `/api/ml/status` & `/api/ml/research/predict/{food,compliance,health,all}`: Verified `clinical_use_allowed = false`, `live_patient_ml_predictions_allowed = false`, synthetic-only (`403` when `synthetic_data = false`), strict feature validation (`422` for negative age).
