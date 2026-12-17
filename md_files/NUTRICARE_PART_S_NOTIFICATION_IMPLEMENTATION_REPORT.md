# NutriCare AI – Part S: Notification System Implementation Report

**Project:** `C:\Mini_project\Nutricare`  
**Date:** 2026-12-15  
**Safety Status:** `ML_RESEARCH_INFERENCE_ENABLED=false` (unchanged; zero ML prediction calls; zero AI prediction notifications created; existing auth/survey/doctor/admin flows preserved)

---

## 1. Files Created and Modified

### Backend Created
- [005_notifications.sql](file:///C:/Mini_project/Nutricare/backend/migrations/005_notifications.sql) — DDL for `notifications`, `notification_preferences`, and `device_tokens`.
- [notification.py](file:///C:/Mini_project/Nutricare/backend/app/models/notification.py) — SQLAlchemy models `Notification`, `NotificationPreference`, `DeviceToken`.
- [fcm_service.py](file:///C:/Mini_project/Nutricare/backend/app/services/fcm_service.py) — FCM HTTP v1 sender with invalid/unregistered token deactivation.
- [notification.py](file:///C:/Mini_project/Nutricare/backend/app/schemas/notification.py) — Pydantic schemas & role-based `ROLE_EVENT_TYPES` validation (rejecting AI prediction event types).
- [notification.py](file:///C:/Mini_project/Nutricare/backend/app/routers/notification.py) — FastAPI notification, device token, and preferences router.
- [test_notifications.py](file:///C:/Mini_project/Nutricare/backend/tests/test_notifications.py) — 4 backend test cases covering patient/doctor/admin roles, isolation, FCM push & token cleanup, preferences, and expired sessions.

### Backend Modified
- [__init__.py](file:///C:/Mini_project/Nutricare/backend/app/models/__init__.py), [__init__.py](file:///C:/Mini_project/Nutricare/backend/app/schemas/__init__.py), [main.py](file:///C:/Mini_project/Nutricare/backend/app/main.py), [conftest.py](file:///C:/Mini_project/Nutricare/backend/tests/conftest.py).

### Android Created
- [NotificationModels.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/model/NotificationModels.kt)
- [NotificationApiService.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/data/remote/NotificationApiService.kt)
- [NotificationRepository.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/data/NotificationRepository.kt)
- [NotificationPermissionHandler.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/notifications/NotificationPermissionHandler.kt)
- [NutriCareFirebaseMessagingService.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/notifications/NutriCareFirebaseMessagingService.kt)
- [ReminderWorker.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/notifications/ReminderWorker.kt)
- [ReminderScheduler.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/notifications/ReminderScheduler.kt)
- [NotificationViewModel.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/notifications/NotificationViewModel.kt)
- [NotificationSettingsScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/notifications/NotificationSettingsScreen.kt)
- [NotificationIntegrationTest.kt](file:///C:/Mini_project/Nutricare/app/src/test/java/com/example/nutricare/NotificationIntegrationTest.kt)

### Android Modified
- [libs.versions.toml](file:///C:/Mini_project/Nutricare/gradle/libs.versions.toml) & [build.gradle.kts](file:///C:/Mini_project/Nutricare/app/build.gradle.kts) — added `androidx-work-runtime-ktx` (`2.10.0`) and `firebase-messaging` (`24.1.0`).
- [AndroidManifest.xml](file:///C:/Mini_project/Nutricare/app/src/main/AndroidManifest.xml) — added `POST_NOTIFICATIONS` permission and `NutriCareFirebaseMessagingService`.
- [NotificationScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/dashboard/NotificationScreen.kt) — connected to `NotificationViewModel` with unread badge, mark-as-read, delete, and settings navigation.
- [RetrofitClient.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/data/remote/RetrofitClient.kt) & [AppNavigation.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/navigation/AppNavigation.kt) — wired `getNotificationRepository`, `NotificationViewModel`, `"NOTIFICATIONS"`, and `"NOTIFICATION_SETTINGS"`.

---

## 2. Database Migration (`005_notifications.sql`)

Prepared for manual execution in Supabase SQL Editor:
- `notifications` (`id`, `user_id` FK → `users.id` `ON DELETE CASCADE`, `recipient_role`, `event_type`, `title`, `message`, `is_read`, `read_at`, `created_at`, index `idx_notifications_user_created`)
- `notification_preferences` (`id`, `user_id` UNIQUE FK → `users.id` `ON DELETE CASCADE`, category toggles, `breakfast_time`, `lunch_time`, `dinner_time`, `water_interval_minutes`, `updated_at`)
- `device_tokens` (`id`, `user_id` FK → `users.id` `ON DELETE CASCADE`, `fcm_token` UNIQUE, `platform`, `is_active`, `last_seen_at`, `created_at`, index `idx_device_tokens_user_active`)

---

## 3. Backend API Endpoints

- `POST /api/notifications/device-tokens` — Register/refresh authenticated user's FCM token.
- `DELETE /api/notifications/device-tokens` — Deactivate device token.
- `GET /api/notifications` — List authenticated user's notifications + `unread_count`.
- `GET /api/notifications/unread-count` — Retrieve unread count.
- `POST /api/notifications` — Role-validated notification creation (`patient`: `meal_reminder`, `water_reminder`, `survey_reminder`, `appointment_update`; `doctor`: `patient_assigned`, `patient_survey_updated`, `appointment_request`; `admin`: `doctor_registered`, `doctor_approval_request`, `system_alert`). Blocks AI prediction events (`422`) and enforces user/doctor-assignment isolation (`403`).
- `PATCH /api/notifications/{notification_id}/read` — Owner-only mark as read (`403` for other users).
- `DELETE /api/notifications/{notification_id}` — Owner-only delete (`403` for other users).
- `GET /api/notifications/preferences` & `PUT /api/notifications/preferences` — Get/upsert preferences & configurable reminder times (`HH:MM`, `water_interval_minutes >= 15`).

---

## 4. FCM & Android Implementation

- **FCM Backend:** [fcm_service.py](file:///C:/Mini_project/Nutricare/backend/app/services/fcm_service.py) sends via FCM HTTP v1 using backend-only environment variables (`FIREBASE_PROJECT_ID`, `FIREBASE_ACCESS_TOKEN`), deactivates `404`/`410`/`UNREGISTERED` tokens, and fails safely (`fcm_unconfigured`) when credentials are absent.
- **FCM Android:** [NutriCareFirebaseMessagingService.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/notifications/NutriCareFirebaseMessagingService.kt) forwards refreshed tokens to FastAPI when authenticated and displays incoming pushes using Android 13+ `POST_NOTIFICATIONS` permission checks (`NotificationPermissionHandler`).
- **WorkManager Local Reminders:** [ReminderScheduler.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/notifications/ReminderScheduler.kt) & [ReminderWorker.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/notifications/ReminderWorker.kt) schedule configurable Breakfast, Lunch, Dinner, Water, and Health Survey reminders without hardcoded times.

---

## 5. Test Results

- **Backend (`.\venv\Scripts\python.exe -m pytest -v`):** **`96 passed, 0 failed`** (1 unrelated Starlette `BlockingPortal` deprecation warning), including 4 new notification test suites in `test_notifications.py`.
- **Android (`.\gradlew.bat assembleDebug testDebugUnitTest`):** **`BUILD SUCCESSFUL`** (all unit tests including `NotificationIntegrationTest` passed).

---

## 6. Remaining Limitations

1. [005_notifications.sql](file:///C:/Mini_project/Nutricare/backend/migrations/005_notifications.sql) must be executed manually in Supabase SQL Editor before live PostgreSQL notification persistence.
2. Live FCM push delivery requires adding `google-services.json` (plus `com.google.gms.google-services` plugin if desired) on Android and configuring `FIREBASE_PROJECT_ID` / `FIREBASE_ACCESS_TOKEN` on the FastAPI server.
