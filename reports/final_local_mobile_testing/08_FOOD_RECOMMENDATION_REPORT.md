# 08 — Food Recommendation Report

- **Recommendation Health (`GET /recommendation/health`):** `200 {"status":"READY","clinical_use_allowed":false,"research_mode":true}`
- **Indian / Tamil Nadu Food Logs (`POST /api/nutrition/food-logs`):** **17/17 PASSED** (Idli, Dosa, Pongal, Chapati, Rice, Sambar, Curd rice, Rasam, Ragi, Upma, Banana, Milk, Egg, Chicken, Fried rice, Tea, Coffee).
- **Supported Diseases (`GET /api/nutrition/supported-diseases`):** `200`, **13 supported conditions**.
- **Disease Education (`POST /api/nutrition/explain-disease`):** `200`.
- **Food Alternatives (`POST /api/nutrition/food-alternatives`):** `200`.
- **Meal Plan Generation (`POST /api/nutrition/generate-meal-plan`):** `200` (`scope="daily"`, `language="english"`).
