# 09 — Bug Fix Report

1. **Old Render Default URL in `app/build.gradle.kts:22`** -> Updated to `https://nutricare-main-backend.vercel.app/`.
2. **Nothing OS 4.1 Dark-Mode Status Bar Contrast** -> `SystemBarStyle.light` in `MainActivity.kt`.
3. **Admin Pending Doctor Queue Swipe Limit** -> Added real-time search bar in `AdminDashboardScreen.kt` and `findPendingDoctorAndOpen` in `DoctorWorkflowPhysicalDeviceTest.kt`.
4. **Doctor Login Misleading "Verification Pending" on Non-Doctor `403`** -> Fixed in `DoctorPortalViewModel.kt` to check `pending`/`awaiting` explicitly.
5. **Generic `"Access denied"` in `NutritionRepository.kt`** -> Parses and displays real backend `detail` message.
6. **Stale Diagnostic Button / Error State** -> `AIPredictionScreen.kt` disables button when `researchProxyEnabled == false`; `PatientCareViewModel.kt` clears `errorMessage` on success.
7. **Schema-Mismatch `HTTP 500` Savepoint Guards** -> Applied in `admin.py`, `doctor.py`, and `notifications.py`.
