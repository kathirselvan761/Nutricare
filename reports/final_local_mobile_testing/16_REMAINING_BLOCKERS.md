# 16 — Remaining Blockers

## Model & Clinical Blockers (Unchanged)
1. **`health_trend` target leakage:** Input feature #14 is `'health_trend'`; requires retraining without leakage before any real patient inference.
2. **Missing real-patient historical features:** `dietary_compliance` requires multi-week rolling compliance history; `health_trend` requires quarterly BMI/compliance snapshots.
3. **Independent chronological holdout & calibration:** Still `PENDING`.
4. **Clinical evidence & approval:** `clinical_use_allowed = false`, `patient_facing_rag_allowed = false`, `live_patient_ml_predictions_allowed = false`.

## Minor Code / Environment Notes
5. **`backend/app/routers/notifications.py`:** Uncommitted broad `try/except Exception` blocks return `[]` / default prefs on DB errors; narrow to specific missing-table checks when convenient.
6. **`53_validate_research_api_security.py`:** Targets port `8001` by default (live ML service runs on `8020`).
7. **Chatbot `source` field inspection:** Live proxy responses returned `200` with full replies; `response_source` key was `None` in the top-level dict (check nested schema if UI needs to display source badge).
8. **Cloud deployment:** Intentionally postponed per Strict Local Development Mode.
