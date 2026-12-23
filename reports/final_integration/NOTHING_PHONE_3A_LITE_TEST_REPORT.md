# NutriCare AI — Nothing Phone (3a) Lite Physical Device Test Report

- **Date**: 2026-12-23
- **Device**: Nothing Phone (3a) Lite (`A001T`)
- **Serial**: `00257665J003095`
- **Brand / Manufacturer**: `Nothing`
- **Product / Device**: `GalaxianIND` / `Galaxian`
- **Android Version**: `16` (API Level `36`)
- **Nothing OS Version**: `4.1` (`B4.1-261029-1756`)
- **Display**: `1080x2392`, density `420`
- **OS Night Mode**: `yes`
- **Fingerprint**: `Nothing/GalaxianIND/Galaxian:16/BP2A.250605.031.A3/2610291756:user/release-keys`

## Bugs Found & Fixed
1. **Nothing OS 4.1 / Android 16 Edge-to-Edge Status Bar Contrast** (`app/src/main/java/com/example/nutricare/MainActivity.kt`):
   - **Root Cause**: System dark mode caused `enableEdgeToEdge()` to render white status bar icons on NutriCare's light `#F7FBF7` background.
   - **Fix**: Explicitly set `SystemBarStyle.light(AndroidColor.TRANSPARENT, AndroidColor.TRANSPARENT)` for both `statusBarStyle` and `navigationBarStyle`.
   - **Verification**: Visually verified crisp dark icons (`11:40`, VoNR, `5G+`, signal, battery) in `nothing_phone_live_app_fixed.png`.
2. **Admin Pending Doctor Queue Scalability** (`app/src/main/java/com/example/nutricare/ui/admin/AdminDashboardScreen.kt` + `DoctorWorkflowPhysicalDeviceTest.kt`):
   - **Root Cause**: `19` pending synthetic doctors accumulated in `nutricare_test` sorted oldest-first (`ORDER BY created_at ASC`); UI had no search bar, causing fixed-swipe tests to time out.
   - **Fix**: Added real-time search/filter bar (`testTag("admin_pending_search")`) filtering by name, email, license number, or specialization; added `findPendingDoctorAndOpen(doctorName)` using the search bar (all existing database records preserved).
   - **Verification**: All 4 phases of `verify_doctor_workflow_physical.py` (`tag=dw6525`) passed in `1m34s` on `00257665J003095`.
3. **Hardcoded Previous Redmi Serial Removed** (`backend/scripts/verify_doctor_workflow_physical.py`):
   - Removed hardcoded `d30b08750bd7` and Redmi reference; added dynamic `_resolve_device_serial()`.

## Final Verified Debug APK
- **Path**: `D:\AndroidStudioProjects\Nutricare\app\build\outputs\apk\debug\app-debug.apk`
- **Size**: `20,296,766` bytes
- **SHA-256**: `1ED9674F17BEF6ED1FF51DE59744B6162232B1A6284B2197A1859D7E6C09EF98`
- **Installed on `00257665J003095`**: `Success`

## Verification Summary (Nothing Phone (3a) Lite)
| Category | Test / Suite | Status | Notes |
|---|---|---|---|
| Backend Regression | `pytest` (`81` tests) | **PASSED** | `81 passed, 0 failed` (`37.79s`) |
| Android Unit Tests | `testDebugUnitTest` | **PASSED** | `36 passed, 0 failed` |
| Live API | Main Backend / Auth / ML (3 models) / Contracts / Notifications | **PASSED** | `200 OK`; `clinical_use_allowed=false` |
| Live API | Multilingual Chatbot Proxy (`EN`, `TA`, `TANGLISH`) | **PASSED** | All 3 returned `200 OK` |
| Live API | Nutrition `/supported-diseases` | **PASSED** | `200 OK` (`REQUIRES_CLINICAL_REVIEW`) |
| Live API | Nutrition `/explain-food` & `/explain-disease` | **SAFETY_GATED** | Expected `403` (`ENABLE_RECOMMENDATION_RESEARCH=false`); safety gate intentionally preserved |
| Instrumentation | `ExampleInstrumentedTest` | **PASSED** | On `00257665J003095` |
| Instrumentation | `ChatbotUiComponentTest` | **PASSED** | On `00257665J003095` (`OK (2 tests)` combined in `2.987s`) |
| Instrumentation | `DoctorWorkflowPhysicalDeviceTest` (all 4 phases via `verify_doctor_workflow_physical.py`) | **PASSED** | `tag=dw6525`, `1m34s`: registration, pending block, admin search/reject/approve, review decisions (`approve`, `request_modification`, `reject`), `clinical_use_allowed=false`, 3 lock-screen-safe patient notifications, network-cut recovery, revoked-doctor restart guard |
| Instrumentation | `LivePhysicalDeviceIntegrationTest` | **2/3 PASSED, 1 SAFETY_GATED** | Onboarding/signup/EN-TA-Tanglish UI passed; `explainDisease` hit expected `403` (`ENABLE_RECOMMENDATION_RESEARCH=false`) |
| Notifications | `POST_NOTIFICATIONS` permission cycle & channel | **PASSED** | `granted=false` -> `granted=true` -> `revoked` -> `granted=true`; channel `nutricare_reminders` (`mImportance=3`) |
| Nothing OS / Lifecycle | Cold launch & hot resume | **PASSED** | Cold `1087 ms`, Hot `71 ms`, zero crashes or `AndroidRuntime` errors |
| Cloud / GitHub | `nutricare-cloud` push & Render deploy | **BLOCKED (external)** | Previous check showed `403` (GCM signed in as `kathirselvan761`); no push/deploy attempted |

## Running Local Services (Kept Alive)
- **PostgreSQL**: `127.0.0.1:55432` (`nutricare_test`)
- **Main Backend**: `http://127.0.0.1:8011`
- **AI Chatbot Service**: `http://127.0.0.1:8019`
- **ML & Recommendation Service**: `http://127.0.0.1:8020`

## Clinical Safety Locks Preserved
- `clinical_use_allowed = false`
- `patient_facing_rag_allowed = false`
- `live_patient_ml_predictions_allowed = false`
- `ENABLE_RESEARCH_PREDICTIONS = false`
- `ENABLE_RECOMMENDATION_RESEARCH = false`
