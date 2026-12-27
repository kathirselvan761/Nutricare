# 14 - Remaining Blockers

1. **Live Gemini API Key (`GEMINI_API_KEY`) Not Configured** (`BLOCKED`)
   - `C:\Nutricare\chatbot_service\.env` does not exist and `GEMINI_API_KEY` is not set in the environment.
   - `chatbot_service` runs cleanly in `degraded` mode (`gemini_configured: false`) and serves emergency safety + deterministic educational fallback responses, but live Gemini generation cannot be verified until a valid `GEMINI_API_KEY` is provided.
2. **MIUI Instrumentation Activity Launch Restriction** (`BLOCKED`)
   - On `M2101K6P` (MIUI / Android 13), `createComposeRule()` / `ActivityScenario` in `ChatbotUiComponentTest` and `LivePhysicalDeviceIntegrationTest` stalled waiting on MIUI background activity launch permissions, even though `ExampleInstrumentedTest` and direct `adb shell am start` + `input tap` walkthroughs succeeded.
3. **Clinical Safety & Model 3 Target-Leakage Warning** (`INTENTIONALLY DISABLED`)
   - `clinical_use_allowed = false`, `patient_facing_rag_allowed = false`, and `live_patient_ml_predictions_allowed = false` remain strictly enforced.
   - Model 3 (`health_trend`) still lists `health_trend` among its 14 input features (target leakage warning).
