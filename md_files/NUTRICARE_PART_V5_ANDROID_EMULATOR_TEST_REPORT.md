# NutriCare AI – Part V5: Android Emulator Integration Test Report

## 1. Environment & Connectivity
- **Emulator Device ID:** `emulator-5554` (`sdk_gphone64_x86_64`, `1080x2400`)
- **Application Package:** `com.example.nutricare`
- **Base URL Used:** `http://10.0.2.2:8000/` (passed via `-PNUTRICARE_BASE_URL=http://10.0.2.2:8000/`, preserving `nutricare.baseUrl=http://127.0.0.1:8000/` in `local.properties` for physical devices).
- **Network Permissions & Cleartext:** `AndroidManifest.xml` declares `android.permission.INTERNET` and `android:usesCleartextTraffic="true"`; `app/src/debug/res/xml/network_security_config.xml` sets `<base-config cleartextTrafficPermitted="true" />`.
- **Backend Health (`GET http://127.0.0.1:8000/health`):** `{"status":"healthy","database":"connected"}` (HTTP `200`).

---

## 2. APK Build, Installation & Launch Results
- **Build (`.\gradlew.bat assembleDebug "-PNUTRICARE_BASE_URL=http://10.0.2.2:8000/"`):** `BUILD SUCCESSFUL in 51s` (`38 actionable tasks: 6 executed, 32 up-to-date`).
- **APK Installation (`adb -s emulator-5554 install -r app-debug.apk`):** `Success`.
- **App Launch (`am start -n com.example.nutricare/.MainActivity`):** Launched without crash (`AndroidRuntime:E` empty).
- **Navigation Verification:** Initially resumed an existing saved Admin session (`AdminDashboardScreen`), then logged out cleanly to `LoginScreen` (`Doctor Portal`, `Register Doctor`, `Admin Portal`, `Login`, `Create Account` all preserved).

---

## 3. Emulator-to-Backend & Logcat Findings
- `okhttp.OkHttpClient` Logcat confirmed live HTTP `200 OK` connectivity from `emulator-5554` to `http://10.0.2.2:8000/`:
  - `GET http://10.0.2.2:8000/api/patients/me` -> `200 OK` (`1425ms`)
  - `GET http://10.0.2.2:8000/api/admin/me` -> `200 OK` (`13221ms`)
  - `GET http://10.0.2.2:8000/api/admin/doctors/pending` -> `200 OK` (`13587ms`)
  - `GET http://10.0.2.2:8000/api/admin/overview` -> `200 OK` (`1678ms`)
- One transient `HTTP FAILED: java.io.IOException: unexpected end of stream on http://10.0.2.2:8000/...` occurred on a manual refresh of `/api/admin/doctors/pending` and was handled gracefully by the UI error banner without crashing.

---

## 4. Patient Authentication, Food Recommendation & Prediction History Results
- **Patient Login (`POST /api/auth/login`):** **BLOCKED / NOT EXECUTED ON EMULATOR** — no authorized test patient password is available in the workspace, and per instructions, no credentials were created or guessed.
- **Food Recommendation Screen (Live Emulator Navigation):** **BLOCKED / NOT EXECUTED ON EMULATOR** (requires authenticated patient session on `emulator-5554`; previously verified via Android JVM unit tests in Part V4).
- **Prediction History (`GET /api/ai/research/predictions` on Emulator):** **BLOCKED / NOT EXECUTED ON EMULATOR** (requires authenticated patient session on `emulator-5554`; previously verified via Pytest & Android `MockWebServer` unit tests in Part V4).

---

## 5. Regression Test Results (No Code Modified in Part V5)
- **Backend Pytest (`.\venv\Scripts\python.exe -m pytest -v`, verified in Part V4):** **110 passed, 0 failed, 1 warning in 49.79s**.
- **Android Build & JVM Unit Tests (`.\gradlew.bat assembleDebug testDebugUnitTest`, verified in Part V4):** **BUILD SUCCESSFUL in 3m 9s**.

---

## 6. Remaining Issues & Safety Confirmation
- **Remaining Requirement:** Provide an authorized test patient email + password (e.g. for `testpatient@nutricare.com` or `patient@gmail.com`) to complete live Patient Login, `FoodRecommendationScreen`, and `GET /api/ai/research/predictions` verification on `emulator-5554`.
- **Safety Confirmation:**
  - `ML_RESEARCH_INFERENCE_ENABLED` remains `false`.
  - **Zero** prediction `POST` requests were sent to Render.
  - No `.joblib` artifacts were modified, no real patient data was used as synthetic data, and clinical deployment remains `NOT APPROVED`.
