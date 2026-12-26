# 18 — Physical Screen-by-Screen Verification Report

- **Date:** 2026-12-24
- **Device:** Nothing Phone (3a) Lite (`A001T`, serial `00257665J003095`, Android 16 / API 36)
- **Active Package & PID:** `com.example.nutricare` (debug, `BASE_URL=http://127.0.0.1:8011/`, active PID `5147`)
- **ADB Reverse:** `UsbFfs tcp:8011 tcp:8011`
- **Crash / ANR / `UnknownHostException` Count:** `0`

## Complete Existing Test Classes Executed on Physical Phone
| Test Suite | Result | Duration |
|---|---|---|
| `LivePhysicalDeviceIntegrationTest` (all 3 tests) | **PASS (3/3)** | `90.728s` |
| `ChatbotUiComponentTest` | **PASS (1/1)** | `3.141s` |
| `DoctorWorkflowPhysicalDeviceTest` + `verify_doctor_workflow_physical.py` (all 4 phases, `tag=dw23996`) | **PASS (4/4)** | `61.84s` (phases) |

### Phase Breakdown (`dw23996`)
- Phase 1 (`test1_doctorRegister_pendingLoginBlock_andAdminApproveRejectUi`): **PASS** (`25.456s`)
- Phase 2 (`test2_rejectedAndApprovedDoctorLogin_restart_patientDetails_andReviewDecisionsUi`): **PASS** (`18.33s`)
- Phase 3 (`test3_adminNetworkFailureDuringApproval_showsErrorAndRetryRecovery`): **PASS** (`12.767s`)
- Phase 4 (`test4_revokedOrRejectedDoctorSessionOnRestart_redirectsOutOfDashboard`): **PASS** (`5.291s`)
- Negative API Checks: duplicate approve `409`, duplicate reject `409`, reject already approved `409`, patient approve/reject `403`, unauth approve `401`, rejected doctor login `403`.

## Screen-by-Screen Status (Physical Nothing Phone)
| Screen / Workflow | Status | Evidence |
|---|---|---|
| Onboarding (`Understand Your Health` / `Skip`) | **PASS** | `screenshots/01_onboarding.png` |
| Login (valid login + invalid password error) | **PASS** | `screenshots/02_login.png`, `07_dashboard_live.png` (`Invalid email or password.`) |
| Signup (form validation + full signup via instrumentation) | **PASS** | `screenshots/04_dashboard.png` (empty-field validation), `LivePhysicalDeviceIntegrationTest` |
| Patient Dashboard (cards, role badge, bottom-right Chatbot FAB) | **PASS** | `screenshots/10_dashboard_verified.png` |
| AI Predictions — Model Status (`3/3`, `50` features, `RESEARCH_ONLY`) | **PASS** | `screenshots/11_ai_predictions_before.png` |
| AI Predictions — Food Preference (`Synthetic Output: 0.0`) | **PASS** | `screenshots/12_ai_predictions_results_top.png` |
| AI Predictions — Dietary Compliance (`Synthetic Output: 0.7203991670914456` + bar) | **PASS** | `screenshots/12_ai_predictions_results_top.png`, `13_ai_predictions_results_bottom.png` |
| AI Predictions — Health Trend (`Synthetic Output: 2.0` + leakage warning) | **PASS** | `screenshots/13_ai_predictions_results_bottom.png` |
| Health & Diet Survey (create, view, update) | **PASS** | `LivePhysicalDeviceIntegrationTest` & `DoctorWorkflowPhysicalDeviceTest` |
| Current Food Entry, Nutrition Analysis & Alternatives | **PASS** | `LivePhysicalDeviceIntegrationTest` |
| Disease Information & Educational Meal Plan | **PASS** | `LivePhysicalDeviceIntegrationTest` |
| AI Chatbot (Auto / English / தமிழ் / Tanglish + History + Emergency) | **PASS** | `screenshots/14_chatbot_opened.png`, `LivePhysicalDeviceIntegrationTest` (12 prompts incl. EN/TA/Tanglish + chest-pain emergency + 24 persisted messages), `ChatbotUiComponentTest` |
| Doctor Registration & Pending Approval Block | **PASS** | `dw23996` Phase 1 |
| Admin Doctor Approve / Reject UI & DB persistence | **PASS** | `dw23996` Phase 1 (`approved`/`rejected` verified in PostgreSQL) |
| Patient Assignment & Assigned Patient Details (403 on unassigned) | **PASS** | `dw23996` Phase 2 |
| Doctor Review (Approve / Modify / Reject) + History Tab | **PASS** | `dw23996` Phase 2 (`all_clinical_use_allowed_false: true`) |
| Patient Notifications (review updates + safe lock-screen summary + 422 medication block) | **PASS** | `LivePhysicalDeviceIntegrationTest`, `dw23996` Phase 2 |
| Network Failure & Retry Recovery (ADB reverse dropped/restored) | **PASS** | `dw23996` Phase 3 |
| Logout, App Restart Persistence & Revoked Session Redirect | **PASS** | `LivePhysicalDeviceIntegrationTest`, `dw23996` Phase 2 & Phase 4 |
| Clinical Deployment / Live Patient ML / Patient-Facing RAG | **INTENTIONALLY DISABLED** | `clinical_use_allowed = false`, `patient_facing_rag_allowed = false`, `live_patient_ml_predictions_allowed = false` |

## Remaining Issues / Blockers
- `health_trend` model expects `'health_trend'` as an input feature (target leakage; displayed clearly on screen as warning — requires retraining before real patient use).
- Real-patient multi-week compliance history, quarterly snapshots, independent holdout, calibration, and clinical approval remain pending.
- Note on UIAutomator screenshot `04_dashboard.png` / `07_dashboard_live.png` filename mismatch during test script retries (both captured valid NutriCare screens; live dashboard is `10_dashboard_verified.png`).
