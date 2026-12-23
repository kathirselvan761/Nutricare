# NutriCare AI — Backend API Report

- **Date**: 2026-12-23
- **Main Backend**: `http://127.0.0.1:8011` (PID `20696`, Python `3.11`)
- **Root (`GET /`)**: `200 {"message":"Welcome to NutriCare AI Backend","status":"running"}`
- **Health (`GET /health`)**: `200 {"status":"healthy","database":"connected"}`
- **OpenAPI (`GET /openapi.json`)**: `200 OK` (`78,176` bytes)
- **Backend `pytest` Suite**: **`81 passed, 0 failed`** (`26.17s`, `47` deprecation warnings from Pydantic V1-style `@validator`/`dict()`/`from_orm()`)
- **Database**: Isolated PostgreSQL `16.16` running on `127.0.0.1:55432` (`nutricare_test`)
- **Safety Locks**: `ALLOW_SYNTHETIC_ML_RESEARCH_PROXY = false`
