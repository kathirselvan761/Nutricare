# 10 — Security Report

- **Clinical Safety Locks Preserved**: `clinical_use_allowed = false`, `patient_facing_rag_allowed = false`, `live_patient_ml_predictions_allowed = false`.
- **Android Cloud APK (`BuildConfig.java`)**: HTTPS-only (`https://nutricare-main-backend.vercel.app/`), `DEBUG = false`, zero Gemini/DB/service secrets embedded.
- **Reminder**: Rotate the previously exposed Supabase DB password referenced in historical commits `70a8141` / `77676f4`.
