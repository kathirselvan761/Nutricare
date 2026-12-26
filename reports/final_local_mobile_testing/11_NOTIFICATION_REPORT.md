# 11 — Notification Report

- **Get Preferences (`GET /api/notifications/preferences`):** PASS (`200`)
- **Create Notification (`POST /api/notifications` with `notification_type="WATER_REMINDER"` and `lock_screen_safe_summary`):** PASS (`200`)
- **Mark Read (`PATCH /api/notifications/{id}/read`):** PASS (`200`)
- **Lock-screen Privacy:** Verified `NutricareNotificationHelper.kt` uses a generic `publicPlaceholder` notification for lock-screen privacy.
- **Note:** Uncommitted `try/except Exception` fallback blocks exist in `backend/app/routers/notifications.py` returning `[]`/default prefs on DB exceptions; consider tightening to specific missing-table checks if cloud compatibility is still needed.
