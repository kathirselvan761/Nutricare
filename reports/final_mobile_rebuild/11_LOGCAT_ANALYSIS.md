# 11 - Logcat Analysis

- **Device**: `M2101K6P` (`aaf4df19`, Android `13`)
- **Package**: `com.example.nutricare`
- **Checks**: `FATAL EXCEPTION`, `AndroidRuntime`, `ANR in`, `UnknownHostException`, `SocketTimeoutException`
- **Result**: `PASS` — `0` `FATAL EXCEPTION`, `0` `AndroidRuntime` crashes, `0` `ANR`, and `0` `com.example.nutricare` network/timeout exceptions observed during final physical device testing.
- **Note**: One unrelated `PlayCommon` `UnknownHostException` for `play.googleapis.com` appeared because the device's Wi-Fi/cellular radio is off (USB reverse is used for `127.0.0.1:8011`).
