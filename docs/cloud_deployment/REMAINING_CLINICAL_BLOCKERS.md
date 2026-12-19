# NutriCare AI — Remaining Clinical & Deployment Blockers

## Deployment / Access Blockers (Human Action Required)
1. **GitHub Push Authorization (`403`)**: Authenticate Git Credential Manager as `kathirselvan-42` (or grant Write collaborator permission to `kathirselvan761`) on `https://github.com/kathirselvan-42/Nutricare.git`, then push `feature/cloud-deployment`.
2. **Render Account / Blueprint Apply**: Sign in to Render Dashboard and deploy root `render.yaml`, populating all `sync: false` secrets (`GEMINI_API_KEY`, shared service keys, JWT secret, ML API keys).
3. **Database Migrations on Cloud PostgreSQL**: Run `001_*.sql`, `002_*.sql`, and `003_end_to_end_tables.sql` against `nutricare-postgres-staging` with `sslmode=require`.
4. **Remote Mobile-Data Verification**: Build & install `cloudStaging` APK pointing at the deployed HTTPS backend URL and execute the 15 mobile-data scenarios off USB/local backend.

## Clinical & Research Governance Blockers (Unchanged)
1. **`clinical_use_allowed = false`**: Independent clinical review and regulatory approval have not been completed.
2. **`patient_facing_rag_allowed = false`**: `0` medical documents are clinically approved for production patient RAG.
3. **`live_patient_ml_predictions_allowed = false`**: Existing trained ML models remain research-only (Model 1 predicts ordering propensity, not nutritional suitability; Model 3 carries an unresolved potential target-leakage audit warning on `health_trend`).
4. **Nutrition Database Verification**: Real database rows retain `UNKNOWN_ALLERGEN_STATUS` and unresolved ingredient references; meals remain educational previews only.
