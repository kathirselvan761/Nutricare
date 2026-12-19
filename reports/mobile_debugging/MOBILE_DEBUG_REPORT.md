# NutriCare Android Physical Device Debug Report

## Device

- Serial: `00257665J003095`
- Model: `A001T`
- Android: `16`
- API level: `36`
- ABI: `arm64-v8a`
- USB-debugging device detected and authorized.

## Build and Installation

- Gradle build: `assembleDebug` succeeded.
- Unit-test build: `testDebugUnitTest` succeeded.
- Install task: `assembleDebug installDebug` succeeded.
- Physical-device APK installed successfully.
- Installed package: `com.example.nutricare`.
- Debug APK: `app/build/outputs/apk/debug/app-debug.apk`.

## Physical Runtime

- Application launched successfully.
- No AndroidRuntime/FATAL crash was captured in the focused launch logcat window.
- App process remained running after launch.
- UI hierarchy dump verified the onboarding screen was rendered.
- Displayed onboarding text included:
  - `NutriCare AI`
  - `Understand Your Health`
  - `PERSONAL CARE, ONE STEP AT A TIME`
- UI hierarchy and screenshot were captured from the physical device.

## Backend Connectivity

- Laptop main backend was started on `0.0.0.0:8011`.
- Laptop health endpoint returned HTTP 200:
  `{"status":"healthy","database":"connected"}`.
- ADB reverse forwarding was configured:
  `tcp:8011 -> tcp:8011` and `tcp:8019 -> tcp:8019`.
- `127.0.0.1:8011` is used as the local physical-device-through-USB main-backend base URL.
- Physical-device Chrome reached the reverse-forwarded local address, but the
  captured Chrome hierarchy did not reliably expose page text for an objective
  end-to-end result.
- Full backend login/registration journeys from the app were not conclusively
  verified on the physical device.
- Synthetic login and dashboard navigation were verified.
- Laptop backend was subsequently started on the configured local integration
  port `8011`, and ADB reverse forwarding was configured for `8011/8019`.
- Synthetic patient login reached the patient dashboard on the physical device.
- Dashboard FAB was visible at the bottom-right and opened the chatbot screen.
- The chatbot screen was rendered with language controls, input, send and
  history controls.
- Chatbot session creation was exercised through the main-backend proxy.
- Exact physical-device text entry for a synthetic chatbot question was limited
  by ADB shell text encoding/timing; a manual or deterministic UI automation
  send remains required for an objective chat response assertion.

## Android Unit Tests

- 29 unit tests collected.
- 29 passed.
- 0 failed.
- 0 errors.

## Instrumentation Tests

- `connectedDebugAndroidTest` succeeded.
- One instrumentation test ran on `A001T - 16`.
- 1 passed.
- 0 failed.
- 0 errors.
- Test device property: `00257665J003095`.
- Instrumentation rerun completed successfully after final reinstallation.

## Final Reinstallation Verification

- Debug APK reinstalled successfully after instrumentation.
- Package verified:
  `package:com.example.nutricare`.
- App launched successfully and remained running.
- Final app process PID observed: `3345`.
- Focused final AndroidRuntime logcat window contained no captured fatal
  AndroidRuntime crash.

## Emulator/Device Limitation

- A physical device was available and used.
- No additional emulator was required for this run.
- Automated multi-screen interaction was limited by current UI coordinate and
  hierarchy test coverage.

## Remaining Screen Verification

The project contains doctor/admin/nutrition/notification/chatbot surfaces, but
the following were not objectively verified end-to-end on the physical device:

- Patient registration/login.
- Doctor registration/login/pending approval.
- Doctor dashboard and assigned-patient screens.
- Health/diet surveys.
- Food logging and nutrition analysis.
- Meal plans and explanations.
- Chatbot English/Tamil/Tanglish journeys.
- Notification scheduling and cancellation.
- Backend-backed login and logout.

These require additional deterministic UI automation or manual device interaction.

## Remaining Errors / Blockers

- Local base URL was already loopback in `local.properties`; ADB reverse is
  required for physical-device access.
- Backend and app process could not be considered fully integrated until
  authenticated physical-device requests were verified.
- No emulator-only assumptions were used.
- No credentials or API keys are included in this report.
- Production deployment and live patient/clinical features remain disabled.

## Log/Artifact Locations

- Screenshots/hierarchy:
  `C:\Users\welcome\AppData\Local\Temp\nutricare_launch.png`
  `C:\Users\welcome\AppData\Local\Temp\nutricare_window.xml`
  `C:\Users\welcome\AppData\Local\Temp\nutricare_final.xml`
- Unit test results:
  `app/build/test-results/testDebugUnitTest/`
- Instrumentation results:
  `app/build/outputs/androidTest-results/connected/`
- Debug APK:
  `app/build/outputs/apk/debug/app-debug.apk`
