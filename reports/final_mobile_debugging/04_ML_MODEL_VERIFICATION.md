# 04 — ML Model Verification

| Model | File | Bytes | SHA-256 | Features | Local Inference (`8011 -> 8020`) | Cloud Status |
|---|---|---|---|---|---|---|
| `food_recommendation` (`LightGBM`, cls) | `food_recommendation_model.joblib` | `581801` | `452C7EDD9B31CCBDB6C3FB5CA1D810C9152734B626E49161FCEC6CA9B1D6D048` | 28 | `200 SUCCESS` (`prediction=0`, probs `0.519`/`0.481`) | `BLOCKED` (Vercel missing `ML_SERVICE_URL`) |
| `dietary_compliance` (`LightGBM`, reg) | `dietary_compliance_model.joblib` | `310479` | `A46D3459E540A2478FED0CE9DF4F889417B6A6184F9E28853B012F438F59F022` | 8 | `200 SUCCESS` (`prediction=0.7204`) | `BLOCKED` (Vercel missing `ML_SERVICE_URL`) |
| `health_trend` (`XGBoost`, cls) | `health_trend_model.joblib` | `1082020` | `B549E356077A9364211D9A38C9AB3CCC7C5D000182860644FFBB6EA34BE177C4` | 14 | `200 SUCCESS` (`prediction=2`, probs `0.281`/`0.053`/`0.666`) | `BLOCKED` (Vercel missing `ML_SERVICE_URL`) |

- **Critical Clinical Blockers**: `food_recommendation` predicts ordering likelihood (not medical suitability); `health_trend` contains `'health_trend'` as an input feature (**target leakage audit required**); `clinical_use_allowed = false`, `live_patient_ml_predictions_allowed = false`.
