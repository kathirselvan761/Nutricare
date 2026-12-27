# 15 - Final Project Status

- **Connected Device**: `M2101K6P` (`aaf4df19`), Android `13`, USB debugging `device` (authorized)
- **ADB Reverse**: `tcp:8011 -> tcp:8011`, `tcp:8000 -> tcp:8011`
- **Backend Health (`8011`)**: `PASS` (`{"status":"healthy","database":"connected"}`)
- **Database Health**: `PASS` (PostgreSQL connected, all 31 SQLAlchemy tables present)
- **ML Service (`8020`)**: `PASS` (3/3 models loaded, recommendation engine `READY`, `clinical_use_allowed=false`)
- **Chatbot Service (`8019`)**: `BLOCKED` for live Gemini (`gemini_configured: false`), `PASS` for session DB, emergency safety, and deterministic fallback
- **Fresh APK Build**: `PASS` (`C:\Nutricare\app\build\outputs\apk\debug\app-debug.apk`, `20465910` bytes, SHA256 `953AB3D53F8282B9686055D9B24DD34353E933EEB201B3B9CBB9DD09E685F818`)
- **Installed App**: `com.example.nutricare` v`1.0` (`versionCode=1`), `lastUpdateTime=2026-12-27 10:38:38`, currently open on physical mobile
- **Automated Tests**: Backend `82/82` passed; Android unit `36/36` passed; `ExampleInstrumentedTest` `1/1` passed
- **Screenshots**: Saved in `C:\Nutricare\photo`
- **Local Services**: Left running via `start_nutricare_local.ps1 -WaitDaemon`
