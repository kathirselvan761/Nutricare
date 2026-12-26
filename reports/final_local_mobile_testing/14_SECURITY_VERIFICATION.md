# 14 — Security Verification

- **Clinical & Safety Locks Preserved:**
  - `clinical_use_allowed = false` (ML, Recommendation, Chatbot)
  - `patient_facing_rag_allowed = false`
  - `live_patient_ml_predictions_allowed = false`
- **Secret Handling:** Ephemeral inter-service secrets generated in memory per launch by `START_NUTRICARE_LOCAL.ps1`; never written to Android source, APK, or logs.
- **Transport Security:** Release/main manifest enforces `usesCleartextTraffic="false"`; debug config permits HTTP strictly for `127.0.0.1`, `localhost`, and `10.0.2.2`.
- **Authentication & Authorization:** Unauthenticated `/api/ml/status` returns `401`, pending doctor login returns `403`, duplicate patient registration returns `409`.
- **ML Security Suites:** `53C` (**35/35 PASSED**), `53D` (**16/16 PASSED**).
