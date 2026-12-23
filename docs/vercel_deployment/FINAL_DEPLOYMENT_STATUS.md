# NutriCare AI — Final Vercel Deployment Status

| Area | Status | Notes |
|---|---|---|
| Vercel Project (`nutricare-main-backend`) | `LIVE_READY` | `prj_D3agqHqA3ElXIpn1cwTdnzyTrevA`, Hobby Free (`$0`), linked to `kathirselvan761/Nutricare` |
| Vercel Deployment (`dpl_AeoaCNxGy4Pg1c8u9PcCgH4Z5NM1`) | `BUILD_READY` | Built in `8s` on Python `3.12`, branch `final/nutricare-ai` (`70a8141`) |
| Public HTTPS URL | `https://nutricare-main-backend.vercel.app` | Returns `500` **only** because `DATABASE_URL` is intentionally not yet set |
| Exposed Supabase Credential (`70a8141`) | `CRITICAL_ALERT` | Public repo has plaintext DB password in `backend/.env.example` — **rotate immediately!** |
| Managed PostgreSQL (Neon / Rotated Supabase) | `PENDING_USER_PROVISION` | Set `DATABASE_URL` in Vercel Dashboard + apply `001`–`003` migrations |
| Chatbot & ML Services (`Render`) | `PENDING_RENDER_AUTH` | Deploy separately via existing `render.yaml` (`chatbot_service` `11.95 MB`, `ml_service` `3.31 MB`) |
| Local Vercel Prep (`vercel.json` + `NullPool`) | `COMPLETE_UNPUSHED` | `SERVERLESS_NULLPOOL_OK`; backend `pytest` **`81/81` passed** |
| Android `cloudStaging` APK & Mobile-Data E2E | `PENDING_DB_AND_USB` | Build with `-PNUTRICARE_CLOUD_BASE_URL=https://nutricare-main-backend.vercel.app/` once `/health` returns `200` |
| Infrastructure Cost Incurred | `$0` | Hobby free plan only |

## Global Clinical Safety Restrictions (Preserved)
- `clinical_use_allowed = false`
- `patient_facing_rag_allowed = false`
- `live_patient_ml_predictions_allowed = false`
- `ALLOW_SYNTHETIC_ML_RESEARCH_PROXY = false`
