# NutriCare AI — ML Integration Report

- **Date**: 2026-12-23
- **ML Service Endpoint**: `http://127.0.0.1:8020` (`ml_service/deployment/main.py`)
- **Health (`GET /health`)**: `200 {"status":"healthy","project":"NutriCare AI","total_models":3,"loaded_models":3,"failed_models":0,"clinical_use_allowed":false}`
- **Recommendation Health (`GET /recommendation/health`)**: `200 {"status":"READY","clinical_use_allowed":false,"research_mode":false}`
- **Loaded Models (`GET /models`, `50` total input features)**:
  - `food_recommendation`: `LOADED`, `LightGBM`, `classification`, `28` features, `clinical_use_allowed=false`
  - `dietary_compliance`: `LOADED`, `LightGBM`, `regression`, `8` features, `clinical_use_allowed=false`
  - `health_trend`: `LOADED`, `XGBoost`, `classification`, `14` features, `clinical_use_allowed=false`
- **Safety Gating**: `ENABLE_RESEARCH_PREDICTIONS=false`, `ENABLE_RECOMMENDATION_RESEARCH=false` — restricted recommendation/explanation routes return `403` as designed.
- **ML `pytest` Status**: `NOT TESTED` via `D:\NutriCare_AI_ML\.venv` (`pytest` not installed in that venv); live HTTP model loading and safety checks verified.
