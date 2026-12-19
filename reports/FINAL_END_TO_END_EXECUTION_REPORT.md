# Final Android End-to-End Execution Report

## Physical Device

- Serial: `00257665J003095`
- Model: `A001T`
- Android: `16`
- API: `36`
- ABI: `arm64-v8a`
- USB authorization: confirmed

## Local Services

- Main backend: port `8011`, `/health` returned 200 locally.
- Chatbot: port `8019`, `/api/v1/chatbot/ready` returned 200.
- ML/recommendation: port `8020`, `/health` and `/recommendation/health`
  returned 200 with live ML flags disabled.
- ADB reverse forwarding was configured for ports `8011` and `8019`.

## Android

- `assembleDebug`: passed.
- Debug APK installed successfully.
- App launched successfully.
- Synthetic patient login reached the patient dashboard.
- Dashboard chatbot FAB was present and opened the chatbot screen.
- Chatbot screen rendered language controls, input, send and history controls.
- Unit tests: 29 passed.
- Instrumentation: 1 passed.

## Chatbot Proxy

- Authenticated chatbot session creation was verified through the main backend.
- Chatbot proxy 500 caused by missing mirror tables was reproduced and patched
  to fail-safe upstream operation when mirror tables are unavailable.
- Objective physical-device send/response automation remains blocked by ADB
  text-entry/timing limitations.

## Nutrition and ML

- ML/recommendation service loaded 3 models.
- Clinical use remained disabled.
- Recommendation health endpoint remained available in research-only mode.
- Full physical nutrition/meal-plan workflow was not objectively verified.

## Remaining Blockers

- Deterministic physical-device chatbot send/response automation.
- Full physical patient/doctor workflows.
- Production PostgreSQL migration authorization.
- Live credentials/deployment.
- Independent chronological ML holdout.
- Clinical review and activation.

## APK

- Path: `app/build/outputs/apk/debug/app-debug.apk`
- SHA256: `8C3BB65E26A4EDD5610BCA3A8F38D4FCD2B216DC4362AFEA19E28C2CB5D84992`
