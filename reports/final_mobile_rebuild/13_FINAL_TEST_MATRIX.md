# 13 - Final Test Matrix

| Suite / Area | Scope | Result | Details |
| --- | --- | --- | --- |
| Backend `pytest` | `C:\Nutricare\backend\tests` | `PASS` | `82 passed, 0 failed` |
| Android Unit Tests (`testDebugUnitTest`) | `C:\Nutricare\app\src\test` | `PASS` | `36 tests, 0 failures, 0 errors` (re-run after final `LoginScreen.kt` edit) |
| `ExampleInstrumentedTest` | Physical device `aaf4df19` | `PASS` | `1 test, 0 failures` |
| `ChatbotUiComponentTest` | Physical device `aaf4df19` | `BLOCKED` | MIUI blocked background `ComponentActivity` launch during `createComposeRule()` |
| `LivePhysicalDeviceIntegrationTest` | Physical device `aaf4df19` | `BLOCKED` | Canceled/hung under MIUI instrumentation window focus rules; covered via manual ADB UI walkthrough + live APIs |
| `DoctorWorkflowPhysicalDeviceTest` | Physical device `aaf4df19` | `NOT TESTED` | Covered end-to-end via live APIs (`verify_doctor_admin_workflow.py`) + Doctor Login UI |
| `verify_doctor_workflow_physical.py` | Isolated PG script | `NOT TESTED` | Superseded by live Supabase PostgreSQL verification |
| Live Patient E2E APIs | `127.0.0.1:8011` | `PASS` | Registration, login, profile, surveys, food logs, analysis, disease explain, alternatives, meal plan, notifications |
| Live Doctor & Admin E2E APIs | `127.0.0.1:8011` | `PASS` | Register, approve/reject, assignment, patient views, review decision, notifications, RBAC |
| Live ML & Recommendation APIs | `127.0.0.1:8020` & proxy | `PASS` | 3/3 models loaded, `predict/all` `200`, `clinical_use_allowed=false` |
| Live Chatbot APIs | `127.0.0.1:8019` & proxy | `PASS` (Fallback) / `BLOCKED` (Gemini) | Emergency + multilingual deterministic fallback `200`; live Gemini `BLOCKED` (no `GEMINI_API_KEY`) |
