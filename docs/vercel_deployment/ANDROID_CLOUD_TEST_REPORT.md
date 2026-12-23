# NutriCare AI — Android Cloud Test Report (Vercel)

- **Date**: 2026-12-23
- **Target Device**: Nothing Phone (3a) Lite (`A001T`, serial `00257665J003095`, Android `16` / API `36`, Nothing OS `4.1`)
- **Current USB Connection State**: Not connected (`adb devices -l` returned empty list)
- **Android `cloudStaging` Build Type**: Ready in `app/build.gradle.kts` (`applicationIdSuffix = ".staging"`, `isDebuggable = false`, reads `-PNUTRICARE_CLOUD_BASE_URL=https://...`, no embedded secrets)
- **Remote Mobile-Data E2E Status**: `BLOCKED_PENDING_VERCEL_URL_AND_DEVICE_RECONNECT`

## Build Command Once Vercel HTTPS URL Is Live
```powershell
.\gradlew.bat assembleCloudStaging -PNUTRICARE_CLOUD_BASE_URL=https://<your-vercel-backend>.vercel.app/ --no-daemon
```
