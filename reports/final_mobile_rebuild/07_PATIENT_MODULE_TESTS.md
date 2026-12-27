# 07 - Patient Module Tests

| Test Case | Result | Evidence |
| --- | --- | --- |
| Splash / Launch & Onboarding | `PASS` | Verified on physical `M2101K6P` (`02_onboarding.png`) |
| Patient Registration (`POST /api/auth/register`) | `PASS` | HTTP `200`, synthetic patient created and persisted |
| Patient Login (`POST /api/auth/login`) | `PASS` | Verified via API (`200`) and physical device UI (`05_patient_dashboard.png`) |
| Invalid Login Validation | `PASS` | API returned `401`; UI displayed `Invalid email or password.` |
| Profile & BMI (`PUT /api/patients/me`) | `PASS` | HTTP `200`, persisted age `32`, height `175.0`, weight `76.5` |
| Health Survey (`POST /api/health-surveys/`) | `PASS` | HTTP `200`, verified on physical device (`07_health_survey.png`) |
| Diet Survey (`POST /api/diet-surveys/`) | `PASS` | HTTP `200`, persisted vegetarian South Indian preferences |
| Food Logging (`POST /api/nutrition/food-logs`) | `PASS` | HTTP `200`, persisted breakfast log |
| Nutritional Analysis (`GET /api/nutrition/analysis`) | `PASS` | HTTP `200` after additive table migration |
| Disease Explanation (`POST /api/nutrition/explain-disease`) | `PASS` | HTTP `200` |
| Food Alternatives (`POST /api/nutrition/food-alternatives`) | `PASS` | HTTP `200` |
| Educational Meal Plan (`POST /api/nutrition/generate-meal-plan`) | `PASS` | HTTP `200` |
| Notifications & Reminders (`GET /api/notifications`) | `PASS` | HTTP `200`, verified unread clinician review inbox on device (`26_notifications.png`) |
| Logout & Session Persistence | `PASS` | Verified logout & re-login on physical device |
