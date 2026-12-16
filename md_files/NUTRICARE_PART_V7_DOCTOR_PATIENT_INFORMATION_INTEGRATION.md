# NutriCare AI – Part V7: Patient Information & Research Data Integration into Doctor Portal

## 1. Initial Audit
- **Backend Already Available:**
  - `doctor.py`: `GET /api/doctors/patients`, `GET /api/doctors/patients/{patient_id}`, `GET /api/doctors/patients/{patient_id}/health-survey`, `GET /api/doctors/patients/{patient_id}/diet-survey`.
  - `historical.py`: `GET /api/doctors/patients/{patient_id}/preferences`, `.../food-logs`, `.../compliance-history`, `.../health-snapshots`.
- **Backend Gap Found:** `GET /api/ai/research/predictions` was restricted to `role == "patient"`, so doctors had no read-only endpoint to inspect an assigned patient's Food Recommendation research history.
- **Android Gap Found:** `DoctorApiService`, `DoctorRepository`, `DoctorPortalViewModel`, and `DoctorPatientDetailsScreen` only fetched/displayed basic patient summary + survey navigation cards and did not yet display Preferences, Food Logs, Compliance History, Health Snapshots, or AI Research Results.

---

## 2. Existing APIs Reused
- `GET /api/doctors/patients/{patient_id}`
- `GET /api/doctors/patients/{patient_id}/health-survey`
- `GET /api/doctors/patients/{patient_id}/diet-survey`
- `GET /api/doctors/patients/{patient_id}/preferences`
- `GET /api/doctors/patients/{patient_id}/food-logs`
- `GET /api/doctors/patients/{patient_id}/compliance-history`
- `GET /api/doctors/patients/{patient_id}/health-snapshots`

---

## 3. New API Added (`backend/app/routers/doctor.py`)
- **`GET /api/doctors/patients/{patient_id}/ai-research/food-predictions`**
  - Protected by `require_approved_doctor` and `_get_assigned_patient_or_403`.
  - Returns `FoodPredictionHistoryResponse` (Food Recommendation only, newest first, paginated `limit`/`offset`, `input_snapshot` omitted, `research_only: true`, `clinical_use_allowed: false`).
  - Strictly read-only; no approval or clinical-recommendation conversion action exists.

---

## 4–5. Files Changed
- **Backend:**
  - `backend/app/routers/doctor.py` (added `get_assigned_patient_food_research_predictions`)
  - `backend/tests/test_doctor_patient_research_access.py` (created)
- **Android:**
  - `app/src/main/java/com/example/nutricare/data/remote/DoctorApiService.kt` (added Preferences, FoodLog, WeeklyCompliance, QuarterlyHealthSnapshot DTOs & 5 read-only endpoints)
  - `app/src/main/java/com/example/nutricare/data/DoctorRepository.kt` (added 5 repository methods)
  - `app/src/main/java/com/example/nutricare/ui/doctor/DoctorPortalViewModel.kt` (added per-section loading, data, error, and retry methods; `404` preferences handled gracefully as empty)
  - `app/src/main/java/com/example/nutricare/ui/doctor/DoctorPatientDetailsScreen.kt` (organized into all 8 Material 3 sections with loading/empty/error+Retry states)
  - `app/src/test/java/com/example/nutricare/DoctorPatientDetailsIntegrationTest.kt` (created)
  - `md_files/NUTRICARE_PART_V7_DOCTOR_PATIENT_INFORMATION_INTEGRATION.md` (created)

---

## 6–8. Patient Information, Historical Data & AI Research Integration (`DoctorPatientDetailsScreen.kt`)
1. **Patient Overview:** Name, email, phone, age, gender, height, weight, BMI (computed only when height & weight > 0), activity level, fitness goal.
2. **Health Information:** Diagnosed conditions, smoking status, medications, plus read-only link to `DoctorHealthSurveyViewScreen` (empty state if missing).
3. **Diet Information:** Food preference, dietary restrictions, food allergies, meals/day, water intake, plus read-only link to `DoctorDietSurveyViewScreen` (empty state if missing).
4. **Dietary Preferences:** Fitness goal, cuisine preferences, dietary notes (`404` -> clean empty state).
5. **Food History:** Logged foods, meal category, cuisine type, quantity, `consumedAt` date.
6. **Compliance History:** `isoYear`, `weekOfYear`, `healthComplianceRate`.
7. **Health History:** `snapshotYear`, `quarter`, `currentBmi`, `healthTrend`.
8. **AI Research Results (Read-Only):** Prominent `RESEARCH ONLY • NOT A MEDICAL RECOMMENDATION` banner, predicted class (`Class 1: Ordered` / `Class 0: Not ordered`), uncalibrated order score, and timestamp.

---

## 9. Security & Authorization Tests (`test_doctor_patient_research_access.py`)
- Assigned approved doctor reads `food-logs`, `compliance-history`, `health-snapshots`, and `ai-research/food-predictions` (`200`, `research_only=True`, `clinical_use_allowed=False`, excludes `health_trend` and `input_snapshot`).
- Unassigned doctor -> `403`.
- Reassigned-away doctor -> `403`.
- Pending doctor -> `403`.
- Patient accessing doctor endpoint -> `403`.

---

## 10–11. Test & Build Results
- **Backend Pytest (`.\venv\Scripts\python.exe -m pytest -v`):** **112 passed, 0 failed, 2 warnings in 49.23s** (**PASS**).
- **Android Build & JVM Unit Tests (`.\gradlew.bat assembleDebug testDebugUnitTest`):** **BUILD SUCCESSFUL in 1m 5s** (`45 actionable tasks: 8 executed, 37 up-to-date`) (**PASS**).
- **Live Emulator Verification:** Not executed in Part V7 (verified via backend Pytest + Android `MockWebServer` unit tests).

---

## 12–13. Remaining Blockers & Exact Next Steps for Part V8
- **Safety:** `ML_RESEARCH_INFERENCE_ENABLED` remains `false`; zero Render prediction `POST` requests were sent.
- **Next Steps (Part V8):** Implement doctor-authored dietary recommendation creation & patient-facing recommendation viewing on top of the verified assigned-patient clinical context.
