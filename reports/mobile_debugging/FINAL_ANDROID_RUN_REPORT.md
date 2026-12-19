# Final Android Run Report

## Device

- Serial: `00257665J003095`
- Model: `A001T`
- Android: `16`
- API: `36`
- ABI: `arm64-v8a`

## Build

- `assembleDebug`: passed.
- `testDebugUnitTest`: passed.
- `connectedDebugAndroidTest`: passed.
- Unit tests: 29 passed.
- Instrumentation tests: 1 passed.

## Physical Installation

- APK installed successfully.
- App launched successfully.
- Synthetic login reached the patient dashboard.
- Dashboard chatbot FAB was visible bottom-right and opened the chatbot screen.

## Services

- Main backend: verified locally on port 8011.
- Chatbot: verified locally on port 8019.
- ADB reverse: ports 8011 and 8019.

## Chatbot

- Chatbot screen rendered.
- Language controls rendered.
- Input/send/history controls rendered.
- Authenticated session creation proxy was verified.
- Objective physical-device send/response automation remains blocked by ADB
  text-entry/timing limitations; manual deterministic interaction or Compose UI
  automation is required for an objective round-trip assertion.

## Remaining

- Full physical patient/doctor workflows.
- English/Tamil/Tanglish send/response automation.
- Food/nutrition/meal-plan physical workflows.
- Notifications on device.
- Live backend/chatbot credentials and deployment.
