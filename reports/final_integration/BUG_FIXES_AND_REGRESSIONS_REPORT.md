# Discovered Bugs, Root Causes, Fixes & Regression Tests

1. **ML Windows `413` TCP `ConnectionResetError` (`WinError 10054`)**:
   - Cause: Early `reject(413)` in `D:/NutriCare_AI_ML/deployment/security.py` closed sockets before draining in-flight 70 KB payloads, triggering Windows Winsock RST before `urllib.error.HTTPError.read()` finished reading JSON.
   - Fix: Added bounded `drain_short_body(max_bytes=262144, timeout_seconds=0.05)` and `Connection: close`.
   - Regression: `test_security_middleware_regression.py` + `53 --mode disabled` (`43/43 PASS`).
2. **Underscored Canonical Disease IDs (`type2_diabetes`, `high_cholesterol`, `cardiovascular_disease`, `chronic_kidney_disease`)**:
   - Cause: `disease_aliases.json` mapped space-separated names (`"type 2 diabetes"`) without direct canonical underscored keys in `disease_explanation.py`, `disease_rule_engine.py`, and `knowledge_retrieval.py`.
   - Fix: Canonical underscored + space-normalized lookup against verified `disease_information.json` and rules.
   - Regression: `test_explanation_engine.py::test_canonical_underscored_disease_ids_resolve_cleanly` + live 13/13 `GENERAL_INFORMATION`.
3. **Backend Proxy `4xx`/`429` Misclassification as `502`**:
   - Cause: `chatbot_proxy.py` turned upstream `404/403/422` (including cross-patient session blocks) into `502`; `ml_proxy.py` turned upstream `429` into `502`.
   - Fix: Preserve safe client `4xx`/`429` status codes + `Retry-After` headers.
   - Regression: `backend/tests/test_step47_ml_and_nutrition_proxy.py`.
4. **Android UI & Lifecycle Fixes**:
   - `ChatbotScreen.kt`: Moved error + retry banner above the composer input bar and dismissed IME keyboard on message send.
   - `ChatbotViewModel.kt`: Guarded `ensureActiveSession()` with `isCreatingSession` + `pendingSessionCallbacks` to eliminate duplicate session creation.
   - `RetrofitClient.kt`: Increased `readTimeout` from `30s` to `45s` and `callTimeout` to `60s`.
   - `NutricareNotificationHelper.kt`: Changed channel and notification visibility from `VISIBILITY_PUBLIC` to `VISIBILITY_PRIVATE` with `setPublicVersion(...)`.
   - `NutriCare_AI_Chatbot/chatbot/gemini_service.py`: Added `HttpOptions(timeout=12_000, retry_options=HttpRetryOptions(attempts=1))` so stalled upstream calls cleanly fall back within 12s.
