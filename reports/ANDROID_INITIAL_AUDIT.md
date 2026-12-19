# Android Initial Audit

## Repository

- Workspace: `C:\Users\welcome\AndroidStudioProjects\Nutricare`
- Android package: `com.example.nutricare`
- Active integration branch: `feature/end-to-end-integration`
- Preserved working changes: present

## Build State

- Gradle debug unit tests: passed.
- Debug APK assembly: passed.
- Debug APK: `app/build/outputs/apk/debug/app-debug.apk`.

## Screen and Module Audit

### Implemented

- Onboarding and login.
- Patient registration/profile.
- Patient dashboard.
- Health and diet surveys.
- Doctor/admin registration and login.
- Doctor dashboard/patient screens.
- Admin doctor approval screens.
- Nutrition/meal-plan/monitoring screens.
- Notifications screen.
- Chatbot screen and chat history.
- Dashboard bottom-right chatbot floating action button.

### Partially Verified

- Physical-device login and dashboard navigation.
- Chatbot FAB launch.
- Chatbot session creation through the authenticated main-backend proxy.
- English/Tamil/Tanglish UI controls.
- Dashboard FAB bottom-right placement.
- Chatbot session proxy fail-safe when mirror tables are unavailable.

### Not Objectively Verified End-to-End

- Full patient registration/login from fresh installation.
- Health/diet survey submission on physical device.
- Food logging/nutrition/recommendation/meal-plan physical workflow.
- Chatbot message send/response round trip.
- Tamil/Tanglish message round trips.
- Notification delivery and cancellation.
- Doctor review and feedback workflow on device.
- Logout and session-expiration journeys.

## Backend and Environment

- Main backend local port: `8011`.
- Chatbot local port: `8019`.
- Physical-device ADB reverse ports: `8011`, `8019`.
- Android debug base URL: `http://127.0.0.1:8011/`.
- Chatbot is routed through the main backend, not directly from Android.

## Known Runtime Finding

The chatbot session proxy initially produced an HTTP 500 because the local main
database did not contain mirrored `chat_sessions` tables. The proxy was changed
to continue upstream chatbot operation when mirror tables are unavailable,
rather than fail. Production migration execution remains unauthorized.
