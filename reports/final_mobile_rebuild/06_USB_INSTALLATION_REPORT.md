# 06 - USB Installation Report

- **Status**: `PASS`
- **ADB Executable**: `C:\Users\anand\AppData\Local\Android\Sdk\platform-tools\adb.exe`
- **Device Serial**: `aaf4df19`
- **Device Model**: `M2101K6P` (`sweetin`)
- **Android Version**: `13`
- **ADB Reverse Rules**: `UsbFfs tcp:8011 tcp:8011`, `UsbFfs tcp:8000 tcp:8011`
- **Install Command**: `adb -s aaf4df19 install -r -t "C:\Nutricare\app\build\outputs\apk\debug\app-debug.apk"`
- **Install Result**: `Performing Streamed Install` -> `Success`
- **Installed Package**: `com.example.nutricare` (`versionCode=1`, `versionName=1.0`)
- **Last Update Time**: `2026-12-27 10:38:38`
- **App Data Preserved**: Yes (`-r` upgrade without uninstall or `pm clear`)
