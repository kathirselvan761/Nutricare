# Bug Fix Report — NutriCare AI

- Created [START_NUTRICARE_LOCAL.ps1](file:///D:/AndroidStudioProjects/Nutricare/START_NUTRICARE_LOCAL.ps1), [STOP_NUTRICARE_LOCAL.ps1](file:///D:/AndroidStudioProjects/Nutricare/STOP_NUTRICARE_LOCAL.ps1), [CHECK_NUTRICARE_LOCAL.ps1](file:///D:/AndroidStudioProjects/Nutricare/CHECK_NUTRICARE_LOCAL.ps1), and [INSTALL_NUTRICARE_MOBILE.ps1](file:///D:/AndroidStudioProjects/Nutricare/INSTALL_NUTRICARE_MOBILE.ps1) with dynamic path resolution and safe PID-only shutdown.
- Restored `adb reverse tcp:8011 tcp:8011` and verified `com.example.nutricare` debug APK (`BASE_URL=http://127.0.0.1:8011/`).
- Added [DocumentationScreenshotTest.kt](file:///D:/AndroidStudioProjects/Nutricare/app/src/androidTest/java/com/example/nutricare/DocumentationScreenshotTest.kt) for deterministic Compose-driven real-device screenshot capture.
- Created reusable [capture_app_screenshots.py](file:///D:/AndroidStudioProjects/Nutricare/scripts/capture_app_screenshots.py) with binary-safe ADB `screencap -p` + `pull` + `rm` helper and HTML gallery generator.
- Verified `assembleDebug`, `testDebugUnitTest`, and `lintDebug` all pass with **0 errors**.
