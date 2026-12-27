# NutriCare AI – Phase 1: Complete Functional Validation Report

**Validation Date:** 2026-12-19  
**Mode:** Validation-first (no production config changes, no backend deployment, `ML_RESEARCH_INFERENCE_ENABLED=false` preserved)  
**Environment:**
- Backend: FastAPI (`uvicorn app.main:app --host 0.0.0.0 --port 8000`) connected to Supabase PostgreSQL (`/health` -> `200`, `database: connected`)
- Android: Debug APK (`app-debug.apk`) tested on `emulator-5554` (`Medium_Phone`) with `adb reverse tcp:8000 tcp:8000`
- Automated Suites: `backend/venv/Scripts/python.exe -m pytest -v` and Gradle `assembleDebug` + `testDebugUnitTest`

---

## 1. Automated Test Suite Summary

| Suite / Command | Expected Result | Actual Result | Status | Evidence |
|---|---|---|---|---|
| Backend `pytest -v` (all tests) | All tests pass | `129 passed, 0 failed` (79.94s) | PASS | `backend/tests/` (129/129 passed) |
| Android `.\gradlew.bat assembleDebug` | Build succeeds | `BUILD SUCCESSFUL` in 8s | PASS | 38 tasks up-to-date/executed |
| Android `testDebugUnitTest` (core batch: `DoctorSyntheticFoodResearchTest`, `DoctorPatientDetailsIntegrationTest`, `InputValidationUnitTest`, `ExampleUnitTest`) | All selected unit tests pass | `BUILD SUCCESSFUL` in 10s | PASS | 4 test classes passed |
| Android `testDebugUnitTest` (all 17 test classes in one run) | Completes within 180s | Timed out / hung after 180s in `:app:testDebugUnitTest` | FAIL | Likely MockWebServer/coroutine dispatcher hang in an older test class |

---

## 2. Live API & Supabase Validation Matrix

All live checks below were executed against `http://127.0.0.1:8000` with real Supabase PostgreSQL persistence using temporary test accounts (`CLEANED_TEST_USERS: 11` + `CLEANED_EMU_USERS: 3` verified deleted afterward).

### Section 1: Patient Portal Testing
| Test Case | Expected Result | Actual Result | Status | Evidence |
|---|---|---|---|---|
| Patient registration (`POST /api/auth/register`) | HTTP 200/201 + `access_token` | HTTP 200 + `patient_id` + `access_token` | PASS | `patient_id=9c502e55-2410-4ef2-bc24-79f69a3e3da3` |
| Duplicate email rejection (`POST /api/auth/register`) | HTTP 409 | HTTP 409 | PASS | `{"detail":"An account with this email already exists"}` |
| Patient login (`POST /api/auth/login`) | HTTP 200 + same `patient_id` | HTTP 200 + matching `patient_id` | PASS | `patient_id=9c502e55-2410-4ef2-bc24-79f69a3e3da3` |
| Profile get & update (`GET/PUT /api/patients/me`) | HTTP 200 + updated `full_name` | GET 200, PUT 200 | PASS | `Phase One Patient Updated` |
| Health Survey submit & retrieve (`POST /api/health-surveys/`, `GET /api/health-surveys/{id}`) | HTTP 200/201 + `age=34` | POST 200, GET 200 | PASS | Record persisted & retrieved |
| Dietary Survey submit & retrieve (`POST /api/diet-surveys/`, `GET /api/diet-surveys/{id}`) | HTTP 200/201 + `Vegetarian` | POST 200, GET 200 | PASS | `meals=3` |
| Patient nutritional analysis (`POST/GET /api/patients/me/nutritional-analysis`) | HTTP 200/201 + `meal_groups` items | POST 201, GET 200 | PASS | `items=14, groups=5` |
| Recommendation history & details (`GET /api/patients/me/recommendations`, `/{id}`) | 1 submitted recommendation visible | list=200, detail=200 | PASS | `Phase1 Heart Healthy Plan v2` |
| Notifications (`GET /api/notifications`, `/unread-count`, `/preferences`) | All HTTP 200 | `list=200, unread=200, prefs=200` | PASS | `unread=0` |
| Logout & session revocation (`POST /api/patients/session/revoke`) | HTTP 200 then HTTP 401 on `/me` | revoke=200, after=401 | PASS | Token invalidated |

### Section 2: Doctor Portal Testing
| Test Case | Expected Result | Actual Result | Status | Evidence |
|---|---|---|---|---|
| Doctor registration (`POST /api/doctors/register`) | HTTP 200/201 + `pending` | HTTP 200, `status=pending` | PASS | `doctor_id=e7ed231c-c7f2-4708-baf4-200d977abcce` |
| Pending doctor login blocked (`POST /api/doctors/login`) | HTTP 403 | HTTP 403 | PASS | `Doctor account is pending admin approval` |
| Rejected doctor login blocked (`POST /api/doctors/login`) | HTTP 403 | HTTP 403 | PASS | `Doctor account registration was rejected: Incomplete license verification` |
| Approved doctor login (`POST /api/doctors/login`) | HTTP 200 + token | HTTP 200 | PASS | `doctor_id=e7ed231c-c7f2-4708-baf4-200d977abcce` |
| Assigned patients, details, health & diet history | All HTTP 200 | `200/200/200/200` | PASS | `assigned=1` |
| Section 8B Nutritional Engine (`POST /api/doctors/patients/{id}/nutritional-analysis`) | HTTP 200/201 + suggestions | HTTP 201 | PASS | `engine=nutri-engine-1.0.0, items=14` |
| Section 9 Draft, Edit & Submit Recommendation | `SUBMITTED` | `create=201, edit=200, sub=200` | PASS | `rec_id=7c896713-b43d-4e2a-a348-e1899d181e45` |

### Section 3: Admin Portal Testing
| Test Case | Expected Result | Actual Result | Status | Evidence |
|---|---|---|---|---|
| Admin authentication (`POST /api/admin/login`) | HTTP 200 + token | HTTP 200 | PASS | Admin Bearer token obtained |
| Admin dashboard overview (`GET /api/admin/overview`) | HTTP 200 | HTTP 200 | PASS | Returned patient & survey counts |
| Pending doctor list (`GET /api/admin/doctors/pending`) | HTTP 200 + new pending doctors | HTTP 200 | PASS | `pending_count=2` |
| Doctor approval (`POST /api/admin/doctors/{id}/approve`) | HTTP 200 + `approved` | HTTP 200 | PASS | `e7ed231c-c7f2-4708-baf4-200d977abcce` |
| Doctor rejection with reason (`POST /api/admin/doctors/{id}/reject`) | HTTP 200 + `rejected` + reason | HTTP 200 | PASS | `Incomplete license verification` |
| Approved doctor list (`GET /api/admin/doctors/approved`) | HTTP 200 + approved doctor | HTTP 200 | PASS | `approved_count=3` |
| Patient list & details (`GET /api/admin/patients`, `/{id}`) | Both HTTP 200 | `list=200, detail=200` | PASS | `full_name=Phase One Patient Updated` |
| Doctor assignment (`POST /api/admin/patients/{id}/assign-doctor`) | HTTP 200 | HTTP 200 | PASS | `Doctor assigned to patient successfully` |
| Recommendation activity & engine status (`GET /api/admin/recommendations/activity`, `/engine-status`) | Both HTTP 200 | `activity=200, engine=200` | PASS | Both endpoints returned valid JSON |

### Section 4: Nutritional Engine Testing (6 Separate Accounts)
*(Non-clinical decision-support rule verification only; clinical validation is not claimed.)*
| Scenario | Expected Result | Actual Result | Status | Evidence |
|---|---|---|---|---|
| Vegetarian patient | HTTP 200/201, no meat/fish/egg items | HTTP 201, `recs=15` | PASS | `top=Moong Dal Chilla (Savory Lentil Crepe) (score=83.82)` |
| Non-vegetarian patient | HTTP 200/201, rule-compliant | HTTP 201, `recs=15` | PASS | `completeness=partial, recs=15` |
| Patient with diabetes | HTTP 200/201, rule-compliant | HTTP 201, `recs=15` | PASS | `completeness=partial, recs=15` |
| Patient with hypertension | HTTP 200/201, rule-compliant | HTTP 201, `recs=15` | PASS | `completeness=partial, recs=15` |
| Patient with multiple allergies (`Peanuts`, `Dairy`, `Gluten`) | Strict allergen exclusion | HTTP 201, `recs=15`, 0 allergen hits | PASS | No peanut/dairy/gluten items returned |
| Patient with incomplete information (no surveys) | Safe handling + completeness flag | HTTP 201, `completeness=insufficient`, `recs=15` | PASS | Engine flagged `insufficient` completeness without crashing |

### Section 5: ML Research Predictor Testing
| Test Case | Expected Result | Actual Result | Status | Evidence |
|---|---|---|---|---|
| `ML_RESEARCH_INFERENCE_ENABLED` preserved | `False` | `False` | PASS | `config.ML_RESEARCH_INFERENCE_ENABLED=False` |
| Synthetic research catalog (`GET /api/ai/research/food-catalog`) | 58 dishes, 12 cuisines, 2 profiles | HTTP 200 (`58` dishes, `12` cuisines) | PASS | Returned verified catalog |
| LightGBM prediction with `default_research_profile` (`aloo gobi`, `ambiguous`) | HTTP 200 + class + probabilities | HTTP 200 (`class 0`, `probs={'0': 0.518915, '1': 0.481085}`) | PASS | Real LightGBM model executed |
| LightGBM prediction with `vegetarian_weight_loss_profile` (`dal makhani`, `north_indian`) | HTTP 200 | **HTTP 422** | **FAIL** | `Unknown category 'none' is not accepted for 'allergies'` |
| Prediction persistence & history retrieval | `total=2` | `total=1` (due to `p2` 422 failure) | **FAIL** | Only `aloo gobi` persisted |
| Invalid input rejection (`invalid_dish`) | HTTP 422 | HTTP 422 | PASS | `Unsupported dish_name candidate: 'invalid_dish'` |
| Real patient data rejection (`synthetic_data=false`) | HTTP 403 | HTTP 403 | PASS | `Real patient predictions are disabled.` |

### Section 6: Security Testing
| Test Case | Expected Result | Actual Result | Status | Evidence |
|---|---|---|---|---|
| Patient A cannot access Patient B survey | HTTP 403 | HTTP 403 | PASS | Cross-patient blocked |
| Doctor cannot access unassigned patient | HTTP 403 | HTTP 403 | PASS | Unassigned blocked |
| Pending & rejected doctors blocked from login/portal | HTTP 403 | HTTP 403 | PASS | Both blocked |
| Patient cannot view draft recommendations | Empty list + 403/404 on detail | `list=0, detail=404` | PASS | Draft isolated |
| Patient cannot edit submitted recommendations | HTTP 403/404/405 | HTTP 405 | PASS | Mutation blocked |
| Research inference blocks real patient data (`synthetic_data=false`) | HTTP 403 | HTTP 403 | PASS | Real patient data rejected |
| Role-based access control (patient->admin, doctor->admin, patient->doctor) | All HTTP 403 | `403/403/403` | PASS | Cross-role blocked |

---

## 3. Android Emulator Workflow Tests (`emulator-5554`)

| Role / Workflow | Expected Result | Actual Result | Status | Evidence |
|---|---|---|---|---|
| Patient Portal: Login -> Patient Dashboard | Renders `PATIENT DASHBOARD` + user info + survey cards | Rendered `PATIENT DASHBOARD`, `Emu Phase Patient`, `Account Role: PATIENT` | PASS | `uiautomator` dump verified |
| Doctor Portal: Login -> Dashboard -> My Patients -> Patient Details -> Section 8 Run Prediction | Executes LightGBM prediction & updates UI | Rendered `DOCTOR DASHBOARD`, `Emu Phase Patient`, `Latest Prediction: aloo gobi (ambiguous)`, `Class 0: NOT ORDERED (48.11%)` | PASS | `uiautomator` dump verified |
| Admin Portal: Invalid-form validation check & Valid Login -> Admin Dashboard | Shows validation errors on invalid input; renders `ADMIN DASHBOARD` on valid login | Validation errors displayed; valid login rendered `ADMIN DASHBOARD` + `Pending Doctor Approvals`, `Manage Registered Patients`, `AI Model Status` | PASS | `uiautomator` dump verified |

---

## 4. Failed Functionality, Root Causes & Required Corrections

### Issue 1 (HIGH): `vegetarian_weight_loss_profile` fails ML prediction with HTTP 422
- **Failed Functionality:** `POST /api/ai/research/food-prediction` with `synthetic_profile_id="vegetarian_weight_loss_profile"`.
- **Root Cause:** In `backend/app/services/food_research_predictor.py`, `_SYNTHETIC_PROFILES["vegetarian_weight_loss_profile"]["features"]["allergies"]` is set to `"none"` (lowercase), whereas `complete_categorical_values.json` / `validate_synthetic_features()` expects `"None"` (title-case) or a valid allergen category.
- **Required Correction:** Update `"allergies": "none"` to `"allergies": "None"` (or another exact value from `complete_categorical_values.json["food_recommendation"]["allergies"]`) and add a unit test validating **every** profile in `_SYNTHETIC_PROFILES` through `build_synthetic_food_features()`.

### Issue 2 (MEDIUM): Full `testDebugUnitTest` run across all 17 Android test classes timed out at 180s
- **Failed Functionality:** Running all 17 Android unit test classes in a single `.\gradlew.bat testDebugUnitTest` invocation hung after 180s.
- **Root Cause:** One or more older MockWebServer/coroutine tests likely await an unmocked/non-terminating background coroutine or dispatcher without a timeout, whereas `DoctorSyntheticFoodResearchTest`, `DoctorPatientDetailsIntegrationTest`, `InputValidationUnitTest`, and `ExampleUnitTest` complete in 10s.
- **Required Correction:** Run each older Android unit test class individually (`--tests ...`) to isolate the hanging test and add `withTimeout` / proper coroutine completion polling.

### Issue 3 (INFO / ENVIRONMENT): External Render ML server has `research_predictions_enabled=false`
- **Observation:** `GET https://nutricare-new-ml-model.onrender.com/safety` returns `research_predictions_enabled: false`.
- **Impact:** General `/api/ai/research/predict/*` endpoints remain disabled (`ML_RESEARCH_INFERENCE_ENABLED=false`), while Section 8 synthetic Food Research uses the verified local `food_recommendation_model.joblib` under `ML_SYNTHETIC_FOOD_RESEARCH_ENABLED`.

---

## 5. Prioritized Unresolved Issues & Production Readiness

### Prioritized Unresolved Issues
1. **[P1 – High]** Fix `"allergies": "none"` -> `"None"` in `_SYNTHETIC_PROFILES["vegetarian_weight_loss_profile"]` in `backend/app/services/food_research_predictor.py` and add multi-profile test coverage.
2. **[P2 – Medium]** Isolate and fix the hanging test class in the full 17-class Android `testDebugUnitTest` suite.
3. **[P3 – Medium (Clinical/ML Governance)]** Trained ML models remain uncalibrated research prototypes (`clinical_validation: false`, `probability_calibrated: false`, `fresh_holdout_required: true` in `model_metadata.json`); Health Trend target leakage & Dietary Compliance history integration remain unresolved from prior phases.

### Production Deployment Readiness Confirmation
**NO – NutriCare AI is NOT ready for clinical or unrestricted production deployment yet.**  
While core Patient, Doctor, Admin, Survey, Nutritional Engine, Recommendation, Notification, and RBAC workflows passed live Supabase and emulator validation, **P1** (`vegetarian_weight_loss_profile` 422 defect) must be fixed before releasing the synthetic Food Research predictor, **P2** (full Android test suite hang) should be resolved for CI reliability, and **P3** (ML clinical validation, probability calibration, and Render safety governance) remains explicitly non-clinical / research-only.
