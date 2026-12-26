# 07 — ML Model Verification

## Deployment Model Integrity (SHA256)
| Model | Algorithm | Task | Features | SHA256 |
|---|---|---|---|---|
| `food_recommendation` | LightGBM | classification | 28 | `452C7EDD9B31CCBDB6C3FB5CA1D810C9152734B626E49161FCEC6CA9B1D6D048` |
| `dietary_compliance` | LightGBM | regression | 8 | `A46D3459E540A2478FED0CE9DF4F889417B6A6184F9E28853B012F438F59F022` |
| `health_trend` | XGBoost | classification | 14 | `B549E356077A9364211D9A38C9AB3CCC7C5D000182860644FFBB6EA34BE177C4` |

## Live Synthetic Inference (via Main FastAPI Backend)
- `GET /api/ml/status`: `200`, `loaded_models=3`, `research_proxy_enabled=true`, `clinical_use_allowed=false`
- `GET /api/ml/models/{food_recommendation,dietary_compliance,health_trend}`: ALL `200`
- `POST /api/ml/research/predict/food`: `200`, prediction = `0`
- `POST /api/ml/research/predict/compliance`: `200`, prediction = `0.7203991670914456`
- `POST /api/ml/research/predict/health`: `200`, prediction = `2`

## Security Validations
- `53C_validate_middleware_security.py`: **35/35 PASSED**
- `53D_validate_error_privacy.py`: **16/16 PASSED**

## Known Model Limitations (Unchanged)
- `health_trend` expects input feature `'health_trend'` (target leakage — requires retraining before real patient use).
- `dietary_compliance` requires multi-week rolling compliance history not yet populated for real patients.
- `food_recommendation` reflects ordering preference probability only, not clinical suitability.
- Independent chronological holdout and calibration remain pending.
