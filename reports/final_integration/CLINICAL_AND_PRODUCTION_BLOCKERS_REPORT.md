# Remaining Clinical, ML, Dataset & Production Blockers

1. **Clinical Sign-Off & Real-Patient Activation (`BLOCKED`)**: `clinical_use_allowed = false`, `patient_facing_rag_allowed = false`, and `live_patient_ml_predictions_allowed = false` remain strictly disabled. Qualified clinical review of medical corpus, nutrition rules, and disease considerations is required before patient clinical use.
2. **Dataset Formula & Allergen Quarantine (`BLOCKED`)**: Previously identified unresolved INDB/USDA references, missing verified clinical thresholds, and `NOT_ESTABLISHED` allergen statuses remain fail-closed (`quarantined`) with zero synthetic clinical threshold fabrication.
3. **ML Holdout & Leakage Warnings (`RESEARCH_ONLY`)**: Model 1-3 remain research-only (`target leakage` warning on `health_trend`, probability calibration & independent prospective holdout pending).
4. **Release Build / Signing & Remote Deployment (`BLOCKED`)**: Only debug APK was built and tested locally via USB (`adb reverse`); production release signing, remote HTTPS host deployment, and Git push/merge require explicit authorization.
