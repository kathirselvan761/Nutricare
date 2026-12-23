# NutriCare AI — Bug Fix Report

## Fixes Implemented & Verified in This Session
1. **Missing `JAVA_HOME` in Shell Environment**
   - **Root Cause**: `JAVA_HOME` unset; Android Studio bundles OpenJDK `25.0.4` at `C:\Program Files\Android\Android Studio\jbr`.
   - **Fix**: Exported `JAVA_HOME` and prepended `$JAVA_HOME\bin` to `PATH` for Gradle execution.
   - **Result**: `PASS` (`:app:assembleDebug :app:testDebugUnitTest :app:lintDebug` -> `BUILD SUCCESSFUL in 2m 45s`).
2. **Nothing OS 4.1 / Android 16 Dark-Mode Status Bar Icon Contrast**
   - **Root Cause**: `enableEdgeToEdge()` picked white status bar icons on `#F7FBF7` light theme when OS night mode is `yes`.
   - **Affected File**: `app/src/main/java/com/example/nutricare/MainActivity.kt`
   - **Fix**: Passed `SystemBarStyle.light(AndroidColor.TRANSPARENT, AndroidColor.TRANSPARENT)` for status and navigation bars.
   - **Result**: `PASS` (visually verified on `00257665J003095`).
3. **Admin Pending Doctor Queue Search & Test Determinism**
   - **Root Cause**: `19` pending synthetic doctors exceeded fixed `maxSwipes=16` in `DoctorWorkflowPhysicalDeviceTest`.
   - **Affected Files**: `app/src/main/java/com/example/nutricare/ui/admin/AdminDashboardScreen.kt`, `app/src/androidTest/java/com/example/nutricare/DoctorWorkflowPhysicalDeviceTest.kt`
   - **Fix**: Added real-time `admin_pending_search` filter bar and `findPendingDoctorAndOpen(doctorName)` helper.
   - **Result**: `PASS` (`DOCTOR_WORKFLOW_PHYSICAL_VERIFICATION_PASSED tag=dw6525`).
4. **Hardcoded Previous Device Serial**
   - **Affected File**: `backend/scripts/verify_doctor_workflow_physical.py`
   - **Fix**: Dynamic `_resolve_device_serial()` honoring `NUTRICARE_DEVICE_SERIAL` or single connected device.
   - **Result**: `PASS`.
5. **Security Remediation (Public Repo Credential Exposure)**
   - **Affected Files**: `backend/.env.example`, `.gitignore`, untracked `Nutricare KEY TO WORK.txt`.
   - **Fix**: Replaced exposed DB values with placeholders; untracked credential notes file.
   - **Remaining Limitation**: Rotate exposed Supabase DB password and consider history rewrite after rotation.
