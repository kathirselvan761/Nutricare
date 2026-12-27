# 04 - Errors and Fixes

1. **Android `local.properties` Base URL Port Mismatch**
   - **Error**: `nutricare.baseUrl=http://127.0.0.1:8000/` pointed to port `8000` instead of `8011`.
   - **Fix**: Updated `C:\Nutricare\local.properties` to `nutricare.baseUrl=http://127.0.0.1:8011/`.
2. **Hardcoded Machine Paths in Scripts**
   - **Error**: `start_nutricare_local.ps1` referenced `D:\AndroidStudioProjects\NutriCare_AI_Chatbot`, `C:\Users\welcome\...`, and `D:\NutriCare_AI_ML`; `verify_local_pg_migrations.py` referenced `C:\Users\welcome\.local_pgsql`.
   - **Fix**: Updated both files to use `C:\Nutricare` relative paths and `Path.home() / ".local_pgsql"`.
3. **Missing `xgboost` for ML Model 3 (`health_trend`)**
   - **Error**: `ml_service/deployment/main.py` failed to load `health_trend_model.joblib` (`ModuleNotFoundError: No module named 'xgboost'`).
   - **Fix**: Installed `xgboost==3.4.1` in `C:\Nutricare\backend\venv`; all 3 models now load cleanly.
4. **Chatbot Lightweight BM25 Mode Blocked by Top-Level `import faiss` & Missing Packages**
   - **Error**: Missing `PyYAML`, `google-genai`, `langdetect`, `rank-bm25`, `beautifulsoup4`, `tenacity`, `cryptography`, and top-level `import faiss` in `bm25_lightweight` mode; `chatbot/config.py` also raised `ValueError` when `GEMINI_API_KEY` was unset.
   - **Fix**: Installed lightweight BM25 dependencies, made `faiss` lazy/optional in `faiss_index_builder.py`, `semantic_retriever.py`, `faiss_index_storage.py`, `faiss_validator.py`, and allowed `chatbot_service` to start cleanly in degraded mode when `GEMINI_API_KEY` is unconfigured.
5. **Missing End-to-End Tables & Legacy `notifications` Constraints in PostgreSQL**
   - **Error**: `/api/nutrition/analysis` and `/api/nutrition/complete-analysis` returned HTTP 500 (`UndefinedTable: food_analysis_records` and `UndefinedColumn` / `NotNullViolation` on `notifications`).
   - **Fix**: Created missing tables non-destructively via `Base.metadata.create_all(..., checkfirst=True)` and added missing `notifications` columns + dropped legacy `NOT NULL` constraints on `recipient_role` and `event_type`.
6. **Login Screen Portal Row Text Wrapping/Clipping on 1080px Mobile**
   - **Error**: `Admin Portal` wrapped/clipped in `LoginScreen.kt`.
   - **Fix**: Updated `LoginScreen.kt` portal `TextButton` row to `fontSize = 12.sp`, `maxLines = 1`, `softWrap = false`, `PaddingValues(horizontal = 6.dp, vertical = 4.dp)`.
