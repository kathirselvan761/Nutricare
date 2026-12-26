# 05 — Food Recommendation Report

- **Local ML Recommendation Engine (`http://127.0.0.1:8020/recommendation/health`)**: `200 {"status":"READY","clinical_use_allowed":false,"research_mode":false}`.
- **Safety Gate**: `ENABLE_RECOMMENDATION_RESEARCH=false` intentionally returns `403` on `/explain-food`, `/explain-disease`, `/food-alternatives`, and `/food-actions`.
- **Cloud Status (`https://nutricare-main-backend.vercel.app/api/nutrition/supported-diseases`)**: `503 {"detail":"ML service is not configured"}`.
