# 12 — Physical Device Test Report

- **Device:** Nothing Phone (3a) Lite (`model:A001T`, `product:GalaxianIND`, serial `00257665J003095`)
- **Android API:** API 36 (Android 16)
- **Installed Package:** `com.example.nutricare` (debug build, `BASE_URL=http://127.0.0.1:8011/`)
- **ADB Reverse:** `UsbFfs tcp:8011 tcp:8011`
- **Active Process:** `com.example.nutricare/.MainActivity` verified in `mCurrentFocus` / `mFocusedApp`
- **Logcat Errors:** Zero crashes, zero `FATAL`, zero `UnknownHostException`, zero `ConnectException`.
- **Instrumentation Tests Executed on Device:**
  - `ExampleInstrumentedTest`: **PASS (`OK (1 test)`, 0.007s)**
  - `ChatbotUiComponentTest`: **PASS (`OK (1 test)`, 3.454s)**
- **Privacy Note:** An initial screenshot accidentally captured the notification shade and was immediately deleted.
