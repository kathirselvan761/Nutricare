# Notification & Daily Monitoring Privacy Report

- `POST /api/monitoring/daily` persisted synthetic hydration (`2200 ml`), activity (`35 min`), and energy notes (`200`).
- Doctor review decisions automatically created non-PHI patient notifications; `lock_screen_safe_summary` verified free of condition/patient identifiers.
- `POST /api/notifications` containing medication dosing phrases (`"Insulin dose reminder"`) rejected with `422`.
- Cross-patient `PATCH /api/notifications/{id}/read` blocked with `403`.
- Android `NutricareNotificationHelper` verified using channel `nutricare_reminders` with `VISIBILITY_PRIVATE` + generic `setPublicVersion(...)` lock-screen placeholder.
