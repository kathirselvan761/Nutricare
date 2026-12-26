# Error Report — NutriCare AI

## Errors Identified & Status
1. **Previous mobile hostname error (`No address associated with hostname`):** Caused by `com.example.nutricare.staging` pointing to cloud staging URL. **FIXED** by installing local debug build (`com.example.nutricare`, `BASE_URL=http://127.0.0.1:8011/`) with ADB reverse `tcp:8011 tcp:8011`.
2. **Broken hardcoded paths in `start_nutricare_local.ps1`:** Referenced non-existent `C:\Users\welcome\AndroidStudioProjects\Nutricare\backend`. **FIXED** in `START_NUTRICARE_LOCAL.ps1` (original backed up to `start_nutricare_local.ps1.bak`).
3. **ADB reverse reset after USB reconnect (`transport_id:5`):** **FIXED** by re-applying `adb -s 00257665J003095 reverse tcp:8011 tcp:8011`.
4. **Lint warnings (`lintDebug`):** **0 errors, 27 warnings** (`GradleDependency`: 7, `NewerVersionAvailable`: 7, `UnusedResources`: 7, `UseKtx`: 2, `ObsoleteLintCustomCheck`: 1, `RedundantLabel`: 1, `AndroidGradlePluginVersion`: 1, `UseTomlInstead`: 1).
5. **Known ML model defect (unmodified):** `health_trend` input feature #14 is `'health_trend'` (target leakage — requires retraining before real patient use).
6. **Broad `except Exception` in `backend/app/routers/notifications.py`:** Existing uncommitted fallback returns `[]` / default prefs on DB errors (recommend tightening to specific missing-table checks).
