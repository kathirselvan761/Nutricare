# NutriCare AI — Physical Device Test Report

- **Date**: 2026-12-23
- **Device**: Nothing Phone (3a) Lite (`A001T`, serial `00257665J003095`, Android `16` / API `36`, Nothing OS `4.1`)
- **ADB Reverse**: `UsbFfs tcp:8011 tcp:8011`
- **Install (`adb install -r`)**: `Success` (existing app data preserved)
- **Cold Launch**: `Status: ok`, `LaunchState: COLD`, `TotalTime: 1505 ms`, PID `19208`
- **Logcat Check**: **0 crashes, 0 `FATAL`, 0 `AndroidRuntime` errors** (only benign Compose `hiddenapi` info log).
- **Previously Verified on Same Device (`00257665J003095`)**:
  - `DoctorWorkflowPhysicalDeviceTest` (all 4 phases, `tag=dw6525`): **PASS**
  - `ExampleInstrumentedTest` & `ChatbotUiComponentTest`: **PASS**
  - `POST_NOTIFICATIONS` permission revoke/grant cycle: **PASS**
  - Nothing OS 4.1 dark-mode status bar icon contrast fix: **PASS**
  - `LivePhysicalDeviceIntegrationTest`: **2/3 PASS, 1 safety-gated (`403`)**
