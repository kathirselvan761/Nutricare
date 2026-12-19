# NutriCare AI — ML & Recommendation Service Deployment Report

## Existing Live Deployment Check
- **Existing URL**: `https://nutricare-new-ml-model.onrender.com`
- **Observed `/health` Response**: `200 OK`
  ```json
  {"status":"healthy","project":"NutriCare AI","total_models":3,"loaded_models":3,"failed_models":0,"clinical_use_allowed":false,"timestamp":"2026-12-19T01:55:08.577919+00:00"}
  ```
- **Observed `/recommendation/health` Response**: **`404 Not Found`**
- **Action Taken**: Did **not** overwrite `nutricare-new-ml-model.onrender.com`. Prepared a separate staging service `nutricare-ml-recommendation-staging` in root `render.yaml` (`rootDir: ml_service/deployment`).

## Staged Package Verification (`ml_service/`)
- **Packaged Size**: **`3.31 MB`** (excludes raw/cleaned CSVs up to `1.05 GB`, virtualenvs, and backups).
- **Contents**: `deployment/`, `recommendation_engine/`, and compact `data/processed/recommendation/unified_food_nutrition.csv` (`1.06 MB`).
- **Import Smoke Test**: `ML_STAGING_IMPORT_OK NutriCare AI 1.2.0 False` (`CLINICAL_USE_ALLOWED = False`).

## Trained Model Artifact SHA-256 Verification (Source vs Staged)
| Model File | Match | SHA-256 |
|---|---|---|
| `model1_food/food_recommendation_model.joblib` | `True` | `452C7EDD9B31CCBDB6C3FB5CA1D810C9152734B626E49161FCEC6CA9B1D6D048` |
| `model2_compliance/dietary_compliance_model.joblib` | `True` | `A46D3459E540A2478FED0CE9DF4F889417B6A6184F9E28853B012F438F59F022` |
| `model3_health/health_trend_model.joblib` | `True` | `B549E356077A9364211D9A38C9AB3CCC7C5D000182860644FFBB6EA34BE177C4` |

## Safety Restrictions Preserved
- `ENABLE_RESEARCH_PREDICTIONS = "false"`
- `ENABLE_RECOMMENDATION_RESEARCH = "false"`
- `clinical_use_allowed = false`
