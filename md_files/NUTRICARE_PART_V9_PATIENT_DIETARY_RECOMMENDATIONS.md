# NutriCare AI – Part V9: Patient-Facing Dietary Recommendation Management

**Status:** PASS (Backend & Android build/unit tests passed; live emulator UI testing NOT TESTED)  
**Safety Compliance:** `ML_RESEARCH_INFERENCE_ENABLED=false`, zero Render prediction POST calls, zero clinical approval actions, `006_doctor_dietary_recommendations.sql` not re-executed, AI research outputs and doctor-authored recommendations remain strictly separate.

---

## 1. Files Created and Modified

### Created
- `backend/tests/test_patient_recommendations.py`
- `app/src/main/java/com/example/nutricare/ui/dashboard/PatientRecommendationsScreen.kt`
- `app/src/test/java/com/example/nutricare/PatientRecommendationsViewModelTest.kt`
- `md_files/NUTRICARE_PART_V9_PATIENT_DIETARY_RECOMMENDATIONS.md`

### Modified
- `backend/app/schemas/doctor_recommendation.py` (added `PatientRecommendationMealResponse`, `PatientRecommendationResponse`)
- `backend/app/schemas/__init__.py` (exported patient recommendation response schemas)
- `backend/app/routers/patient.py` (added `_require_patient_user`, `GET /api/patients/me/recommendations`, `GET /api/patients/me/recommendations/{recommendation_id}`)
- `backend/app/schemas/notification.py` (added `"dietary_recommendation_submitted"` to `ROLE_EVENT_TYPES["patient"]`)
- `backend/app/routers/doctor.py` (added patient `Notification` creation + safe `send_fcm_notification_to_user` call inside `submit_doctor_recommendation`)
- `app/src/main/java/com/example/nutricare/data/remote/PatientApiService.kt` (added `PatientRecommendationMealResponse`, `PatientRecommendationResponse`, `getMyRecommendations`, `getMyRecommendation`)
- `app/src/main/java/com/example/nutricare/data/PatientProfileRepository.kt` (generalized `executeCall<T>`, added `getMyRecommendations`, `getMyRecommendation`)
- `app/src/main/java/com/example/nutricare/ui/dashboard/DashboardViewModel.kt` (added recommendation list/detail state, loading/error states, `loadRecommendations`, `selectRecommendation`, `loadRecommendationDetail`, `clearSelectedRecommendation`)
- `app/src/main/java/com/example/nutricare/ui/dashboard/DashboardScreen.kt` (added `onNavigateToRecommendations` and `Doctor Dietary Recommendations` action card)
- `app/src/main/java/com/example/nutricare/navigation/AppNavigation.kt` (added `PATIENT_RECOMMENDATIONS` route and `BackHandler` entry)

---

## 2. API Endpoints and Response Schemas

1. **`GET /api/patients/me/recommendations`**
   - Returns `list[PatientRecommendationResponse]` ordered newest first (`submitted_at DESC, created_at DESC, id DESC`).
   - Filters strictly by `patient_id == current_patient.id` and `status IN ('SUBMITTED', 'UPDATED')`.
2. **`GET /api/patients/me/recommendations/{recommendation_id}`**
   - Returns `PatientRecommendationResponse` for the authenticated patient when `status IN ('SUBMITTED', 'UPDATED')`; returns `404` otherwise.

**`PatientRecommendationResponse`:**
- `recommendation_id`, `title`, `summary`, `dietary_objective`, `start_date`, `end_date`, `status`, `doctor_comments`, `doctor_name`, `doctor_specialization`, `created_at`, `submitted_at`, `meals` (`list[PatientRecommendationMealResponse]`).

**`PatientRecommendationMealResponse`:**
- `meal_type`, `meal_time`, `food_name`, `quantity`, `unit`, `preparation_notes`, `additional_notes`, `sort_order`.

Only safe doctor display fields (`doctor_name`, `doctor_specialization`) are returned—no doctor email, phone, license number, or account credentials are exposed.

---

## 3. Database Verification

- Reuses existing `doctor_dietary_recommendations` and `doctor_recommendation_meals` tables from `006_doctor_dietary_recommendations.sql`.
- No database migrations were recreated or executed.
- Verified via SQLAlchemy ORM queries in automated tests that `DRAFT` rows are never returned to patients and `SUBMITTED`/`UPDATED` rows with nested meals load cleanly.

---

## 4. Authorization and Security Checks

- `get_current_patient` accepts any active authenticated user, so `_require_patient_user` explicitly enforces `current_user.role == "patient"` and rejects `doctor` and `admin` tokens with HTTP `403`.
- Patient identity is derived exclusively from the authenticated Bearer session; no `patient_id` parameter or request body is accepted.
- Cross-patient access, nonexistent IDs, and `DRAFT` recommendations all return HTTP `404` without leaking record existence.
- Patient endpoints are strictly read-only (`GET`).

---

## 5. Android Screens and Navigation

- **`PatientRecommendationsScreen.kt`:**
  - Displays `"DOCTOR-AUTHORED DIETARY PLAN"` banner clearly separating doctor plans from AI research outputs.
  - **List View:** Title `"My Dietary Recommendations"`, loading progress bar, error + `Retry` button, empty state card, and recommendation cards (title, status badge, dietary objective, start/end dates, submission date, meal count).
  - **Detail View:** Full metadata, doctor name/specialization, summary, objective, date range, doctor comments, and meals grouped by `MealType` (`Breakfast`, `Mid-Morning`, `Lunch`, `Evening Snack`, `Dinner`) with timing, food name, quantity/unit, preparation notes, and additional notes.
  - **Read-Only Restrictions:** No create, edit, delete, draft, or AI approval buttons.
- **Navigation:**
  - Added `"PATIENT_RECOMMENDATIONS"` route and `BackHandler` in `AppNavigation.kt`.
  - Added `"Doctor Dietary Recommendations"` entry card in `DashboardScreen.kt` (separate from the `"My Diet Plan"` AI card).

---

## 6. Notification Implementation and Limitations

- Updated `submit_doctor_recommendation` in `backend/app/routers/doctor.py` to create a `Notification` row for `rec.patient_id` (`recipient_role="patient"`, `event_type="dietary_recommendation_submitted"`, `title="New Dietary Recommendation"`, `message="Your doctor has submitted a new dietary recommendation. Open NutriCare to view it."`).
- Duplicate notifications on repeated submit calls are prevented because `submit_doctor_recommendation` rejects non-`DRAFT` recommendations with `409 Conflict`.
- Calls `send_fcm_notification_to_user` inside a safe `try/except` block.
- **Limitation:** Live FCM push delivery requires `FIREBASE_PROJECT_ID` and `FIREBASE_ACCESS_TOKEN` environment variables to be configured on the backend; when unconfigured, the database notification is still persisted and `send_fcm_notification_to_user` safely returns `unconfigured`.

---

## 7. Backend Test Results

- **New Tests (`tests/test_patient_recommendations.py`):** 2 test functions passed (empty list `200`, `DRAFT` hidden `404`, `SUBMITTED` & `UPDATED` visible, notification created, meal fields verified, cross-patient `404`, nonexistent `404`, doctor `403`, admin `403`).
- **Full Regression Suite (`.\venv\Scripts\python.exe -m pytest -v`):**
  - **117 passed, 0 failed** (3 deprecation warnings from Starlette/AnyIO).

---

## 8. Android Build and Unit Test Results

- **New Tests (`PatientRecommendationsViewModelTest.kt`):** Passed (list loading, API error + retry, empty state, detail loading with meal data, clear selection).
- **Full Build & Unit Test Command (`.\gradlew.bat assembleDebug testDebugUnitTest`):**
  - **PASS** (`BUILD SUCCESSFUL`, exit code `0`).

---

## 9. Known Issues

- `DashboardScreen.kt` emits Material Icons deprecation warnings (`Icons.Default.List`, `Icons.Default.Send`, `Icons.Default.ExitToApp`, `Icons.Default.ArrowForward`)—pre-existing pattern, compiles cleanly.
- Live FCM push notifications depend on backend Firebase environment variables being set.

---

## 10. Live Emulator Testing Status

- **NOT TESTED** on a live Android emulator or physical device in this phase.

---

## 11. Exact Next Steps for Part V10

1. Run live Android emulator / physical device end-to-end verification across all three roles (Patient, Doctor, Admin) against the running FastAPI + Supabase backend:
   - Doctor authors, saves draft, and submits a dietary recommendation.
   - Verify patient receives the in-app notification and views the submitted recommendation and grouped meal entries in `PatientRecommendationsScreen`.
   - Verify AI research outputs remain separate and read-only throughout.
2. Address any UI/UX polish or deprecation cleanups identified during live device walkthroughs.
