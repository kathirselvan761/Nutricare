# 01 - Project Audit

- **Project**: NutriCare AI
- **Workspace**: `C:\Nutricare`
- **Git Branch**: `final/nutricare-local-verified`
- **HEAD Commit**: `09794ed` (`Finalize NutriCare AI local mobile integration, ML inference, multilingual chatbot, doctor workflows and physical device testing`)
- **Audit Date**: `2026-12-27`

## Components Audited
- **Android Application**: `C:\Nutricare\app` (`com.example.nutricare`, Kotlin + Jetpack Compose, `compileSdk = 37`, `minSdk = 24`, `targetSdk = 37`)
- **Main Backend**: `C:\Nutricare\backend` (Python `3.13.15`, FastAPI `0.168.5`, Uvicorn `0.56.0`, Pydantic `2.14.4`, SQLAlchemy `2.1.10`)
- **ML & Recommendation Service**: `C:\Nutricare\ml_service` (`deployment/` + `recommendation_engine/`)
- **Chatbot Service**: `C:\Nutricare\chatbot_service` (FastAPI + `google-genai` + `rank-bm25` + multilingual safety engine)
- **Local Automation Scripts**: `start_nutricare_local.ps1`, `STOP_NUTRICARE_LOCAL.ps1`, `CHECK_NUTRICARE_LOCAL.ps1`, `INSTALL_NUTRICARE_MOBILE.ps1`

## Hardcoded Path Audit
- Updated `C:\Nutricare\start_nutricare_local.ps1` to remove `D:\AndroidStudioProjects\NutriCare_AI_Chatbot`, `C:\Users\welcome\AndroidStudioProjects\NutriCare_AI_Chatbot`, and `D:\Nutricare_AI_ML` / `D:\NutriCare_AI_ML`, pointing to `C:\Nutricare\chatbot_service` and `C:\Nutricare\ml_service`.
- Updated `C:\Nutricare\backend\scripts\verify_local_pg_migrations.py` to replace hardcoded `C:\Users\welcome\.local_pgsql` with `NUTRICARE_LOCAL_PG_ROOT` / `Path.home() / ".local_pgsql"`.
- Updated `C:\Nutricare\local.properties` `nutricare.baseUrl` from `http://127.0.0.1:8000/` to `http://127.0.0.1:8011/`.
