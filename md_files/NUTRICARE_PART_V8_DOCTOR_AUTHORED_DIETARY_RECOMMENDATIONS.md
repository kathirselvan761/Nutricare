# NutriCare AI – Part V8: Doctor-Authored Dietary Recommendation Management

**Status:** PASS (Backend & Android unit/build checks passed; Supabase migration prepared for manual SQL Editor execution; live emulator/device UI testing NOT TESTED in this phase)  
**Safety Compliance:** `ML_RESEARCH_INFERENCE_ENABLED=false`, zero Render prediction POST calls, zero clinical approval actions, AI research outputs and doctor-authored recommendations remain strictly separate.

---

## 1. Initial Audit

An inspection of the existing backend and Android codebase before implementation confirmed:

- **Backend Models & Tables:** `User`, `Doctor`, `DoctorPatientAssignment`, `HealthSurvey`, `DietSurvey`, `AiPrediction`, `PatientPreference`, `PatientFoodLog`, `PatientWeeklyCompliance`, `PatientQuarterlyHealthSnapshot`, `Notification`, `NotificationPreference`, `DeviceToken`, and `PatientSession` existed. **No** doctor-authored dietary recommendation or recommendation meal table existed.
- **Backend Routers & Auth:** `backend/app/routers/doctor.py` already provided `require_approved_doctor`, `_get_assigned_patient_or_403`, and read-only patient detail, survey, and Food AI research history endpoints.
- **Android Layer:** `DoctorApiService.kt`, `DoctorRepository.kt`, `DoctorPortalViewModel.kt`, `DoctorPatientDetailsScreen.kt`, and `AppNavigation.kt` already existed and followed MVVM + Retrofit + `Result<T>` + `FormCard` / `FormSectionHeader` conventions. `DoctorPatientDetailsScreen.kt` already displayed Section 8 (read-only AI research predictions) without an approval button.

---

## 2. Database Design

Created two dedicated relational tables in `backend/app/models/doctor_recommendation.py` (registered in `backend/app/models/__init__.py`, `backend/app/main.py`, and `backend/tests/conftest.py`):

1. **`doctor_dietary_recommendations`** (`DoctorDietaryRecommendation`):
   - `id` (`UUID`, PK, `gen_random_uuid()`)
   - `patient_id` (`UUID`, FK -> `users.id` `ON DELETE CASCADE`, not null)
   - `doctor_id` (`UUID`, FK -> `doctors.id` `ON DELETE CASCADE`, not null)
   - `title` (`VARCHAR(200)`, not null)
   - `summary` (`TEXT`, nullable)
   - `dietary_objective` (`VARCHAR(300)`, nullable)
   - `start_date` (`DATE`, nullable)
   - `end_date` (`DATE`, nullable)
   - `status` (`VARCHAR(20)`, not null, default `'DRAFT'`, check `('DRAFT', 'SUBMITTED', 'UPDATED')`)
   - `doctor_comments` (`TEXT`, nullable)
   - `created_at`, `updated_at` (`TIMESTAMPTZ`, not null, default `NOW()`)
   - `submitted_at` (`TIMESTAMPTZ`, nullable)
   - Indexes: `idx_doc_rec_patient_created`, `idx_doc_rec_doctor_patient`, `idx_doc_rec_status`

2. **`doctor_recommendation_meals`** (`DoctorRecommendationMeal`):
   - `id` (`UUID`, PK, `gen_random_uuid()`)
   - `recommendation_id` (`UUID`, FK -> `doctor_dietary_recommendations.id` `ON DELETE CASCADE`, not null)
   - `meal_type` (`VARCHAR(40)`, not null, check `('Breakfast', 'Mid-Morning', 'Lunch', 'Evening Snack', 'Dinner')`)
   - `meal_time` (`VARCHAR(40)`, nullable)
   - `food_name` (`VARCHAR(200)`, not null)
   - `quantity` (`DOUBLE PRECISION`, nullable, check `> 0`)
   - `unit` (`VARCHAR(60)`, nullable)
   - `preparation_notes` (`TEXT`, nullable)
   - `additional_notes` (`TEXT`, nullable)
   - `sort_order` (`INTEGER`, not null, default `0`)
   - `created_at` (`TIMESTAMPTZ`, not null, default `NOW()`)
   - Index: `idx_doc_rec_meals_rec_id`

`ai_predictions` and `doctor_dietary_recommendations` are completely independent tables with no foreign key or conversion link.

---

## 3. SQL Migration Details

Prepared `backend/migrations/006_doctor_dietary_recommendations.sql` using `CREATE TABLE IF NOT EXISTS` and `CREATE INDEX IF NOT EXISTS` for safe manual execution in the Supabase SQL Editor without altering or dropping any existing tables or records.

- **Status:** Prepared and verified against SQLAlchemy models; **NOT TESTED** against live Supabase SQL Editor (manual execution pending by project operator).

---

## 4. Backend APIs

Implemented in `backend/app/routers/doctor.py` with Pydantic schemas in `backend/app/schemas/doctor_recommendation.py`:

| Method | Endpoint | Purpose | Success |
|---|---|---|---|
| `POST` | `/api/doctors/patients/{patient_id}/recommendations` | Create a new `DRAFT` recommendation with optional meals (works with or without AI predictions) | `201 Created` |
| `GET` | `/api/doctors/patients/{patient_id}/recommendations` | List recommendations authored by the authenticated doctor for the assigned patient | `200 OK` |
| `GET` | `/api/doctors/patients/{patient_id}/recommendations/{recommendation_id}` | Retrieve a specific recommendation and its meals | `200 OK` |
| `PUT` | `/api/doctors/patients/{patient_id}/recommendations/{recommendation_id}` | Update fields and/or replace meals on a `DRAFT` recommendation | `200 OK` |
| `POST` | `/api/doctors/patients/{patient_id}/recommendations/{recommendation_id}/submit` | Validate title + at least 1 meal and lock status as `SUBMITTED` with `submitted_at` | `200 OK` |

---

## 5. Authorization Implementation

- All five endpoints depend on `require_approved_doctor`, rejecting unauthenticated (`401`), non-doctor/patient (`403`), and pending-approval doctor (`403`) requests.
- `doctor_id` is always derived from the authenticated `(User, Doctor)` session context—never accepted from the client request body.
- `_get_assigned_patient_or_403` enforces an active `DoctorPatientAssignment` between the authenticated doctor and `patient_id` (`403` if unassigned).
- `_get_doctor_recommendation_or_error` returns `404` when `recommendation_id` does not exist and `403` when `rec.doctor_id != doctor.id` or `rec.patient_id != patient_id`.
- `PUT` and `/submit` return `409 Conflict` when `rec.status != "DRAFT"`, preventing silent overwrites of submitted recommendations.

---

## 6. Android Screens

- **`DoctorPatientDetailsScreen.kt`:**
  - Updated Section 8 (`8. AI Food Recommendation Research Results`) with the explicit warning `"AI RESEARCH OUTPUT – NOT A MEDICAL RECOMMENDATION"`.
  - Added Section 9 (`9. Doctor-Authored Dietary Recommendation`) with a `Create Recommendation` button, separated `Drafts` and `Submitted Recommendations` lists, status badges, loading/error/empty states, and tap-to-open navigation.
- **`DoctorRecommendationEditorScreen.kt`:**
  - Full Material 3 Compose screen supporting plan metadata (`title`, `dietaryObjective`, `summary`, `startDate`, `endDate`, `doctorComments`), multi-meal management (`MealEntryDialog` with `Breakfast`, `Mid-Morning`, `Lunch`, `Evening Snack`, `Dinner`, timing, food name, quantity, unit, preparation notes, additional notes), `Save Draft`, `Submit Plan` (with immutability confirmation dialog), read-only lock for submitted recommendations, and `Create New Revision`.
- **`AppNavigation.kt`:**
  - Added `"DOCTOR_RECOMMENDATION_EDITOR"` route and `BackHandler` mapping back to `"DOCTOR_PATIENT_DETAILS"`.

---

## 7. Recommendation Workflow

1. Doctor opens an assigned patient in `DoctorPatientDetailsScreen`.
2. Doctor optionally reviews patient surveys, historical data, and Section 8 AI research output.
3. Doctor taps `Create Recommendation` (always opens a blank form—never auto-populated from AI output).
4. Doctor enters plan metadata and meal entries, then taps `Save Draft` (`POST` / `PUT`) or `Submit Plan` (`POST .../submit`).
5. Saved drafts appear under `Drafts` and can be reopened and edited.
6. Submitted recommendations appear under `Submitted Recommendations`, are immutable (`409` on backend, read-only fields on Android), and require creating a new recommendation revision for future changes.

---

## 8. Meal Management

- Supports adding, editing, and removing multiple meals per recommendation.
- Enforces allowed meal types (`Breakfast`, `Mid-Morning`, `Lunch`, `Evening Snack`, `Dinner`), non-blank `food_name`, and `quantity > 0` (when provided) on both Android (`DoctorPortalViewModel` + `MealEntryDialog`) and FastAPI (`DoctorRecommendationMealInput`).
- Drafts may be saved with zero meals during authoring, while submission requires at least one meal entry.

---

## 9. AI and Doctor Recommendation Separation

- **Database:** `ai_predictions` and `doctor_dietary_recommendations` are separate tables.
- **Backend:** Doctor recommendation endpoints neither read from nor copy `ai_predictions`; recommendations succeed even with zero AI predictions.
- **Android UI:** Section 8 (`AI Food Recommendation Research Results`) displays the warning `"AI RESEARCH OUTPUT – NOT A MEDICAL RECOMMENDATION"` and has no approval or copy-to-plan button. Section 9 (`Doctor-Authored Dietary Recommendation`) is visually and functionally separate.

---

## 10. Backend Test Results

- **New Test Suite:** `backend/tests/test_doctor_recommendations.py` — **3 passed, 0 failed** (covers draft creation without AI prediction, edit, submit, immutability `409`, new revision, pending doctor `403`, patient `403`, unassigned doctor `403`, cross-patient/cross-doctor `403`, invalid meal types/quantities/dates `422`, and 0-meal submit rejection `422`).
- **Full Regression Suite (`.\venv\Scripts\python.exe -m pytest -v`):**
  - **115 passed, 0 failed** (3 deprecation warnings from Starlette/AnyIO).

---

## 11. Android Build & Test Results

- **New Unit Tests:** `app/src/test/java/com/example/nutricare/DoctorRecommendationViewModelTest.kt` — **2 passed, 0 failed** (covers form validation, meal add/edit/remove, MockWebServer draft save, edit, submit, and ViewModel immutability).
- **Full Build & Unit Test Command (`.\gradlew.bat assembleDebug testDebugUnitTest`):**
  - **PASS** (`BUILD SUCCESSFUL in 25s`, exit code `0`, all 43 unit tests passed).

---

## 12. Remaining Issues

- **Supabase Migration Execution:** `backend/migrations/006_doctor_dietary_recommendations.sql` must be executed manually in the Supabase SQL Editor before using the new recommendation endpoints against the live PostgreSQL database.
- **Physical Device / Emulator UI Verification:** Live end-to-end UI testing on an Android emulator or physical device was **NOT TESTED** in this phase.
- **Minor Kotlin Compiler Warning:** `DoctorRecommendationEditorScreen.kt` line 482 uses `Modifier.menuAnchor()` (deprecated Material 3 overload warning, compiles cleanly).

---

## 13. Exact Next Steps for Part V9

1. Execute `backend/migrations/006_doctor_dietary_recommendations.sql` in Supabase SQL Editor and verify both tables and indexes exist.
2. Implement patient-facing read-only recommendation APIs (e.g., `GET /api/patients/me/recommendations` and `GET /api/patients/me/recommendations/{recommendation_id}`) filtering strictly by `patient_id == current_patient.id` and `status IN ('SUBMITTED', 'UPDATED')` (never exposing `DRAFT` records or other patients' plans).
3. Add the patient-facing Dietary Plan / Doctor Recommendations screen in Android so patients can view their submitted doctor-authored meal plans.
4. Optionally trigger a `Notification` when a doctor submits a dietary recommendation for a patient.
