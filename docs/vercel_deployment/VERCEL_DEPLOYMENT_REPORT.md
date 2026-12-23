# NutriCare AI — Vercel Deployment Report

- **Date**: 2026-12-23
- **Vercel Account / Team**: `kathirselvanv-6152` / `kathirselvan-s-projects` (`team_CM7Nr3kZVlqGgnjw407Kpk2Q`, **Hobby Free Plan — `$0`**)
- **Project**: `nutricare-main-backend` (`prj_D3agqHqA3ElXIpn1cwTdnzyTrevA`)
- **GitHub Branch**: `final/nutricare-ai`
- **Latest Pushed & Deployed Commit SHA**: `e105ba86cf9d5798d037cf722a726f659acf8b57`
- **Latest Preview Deployment**: `dpl_HQoQLjtd6U1BqUKoFNu38GKurDc4` (`READY`)
  - URL: `https://nutricare-main-backend-lyy2nx7z4-kathirselvan-s-projects.vercel.app`
  - Inspector: `https://vercel.com/kathirselvan-s-projects/nutricare-main-backend/HQoQLjtd6U1BqUKoFNu38GKurDc4`
- **Production Alias URL**: `https://nutricare-main-backend.vercel.app` (still pointing to `dpl_AeoaCNxGy4Pg1c8u9PcCgH4Z5NM1` until promoted or configured with `DATABASE_URL`)

## Phase 1 — Security Remediation Completed
Two files in the **public** repository `kathirselvan761/Nutricare` were found to contain database credentials (no values printed here):
1. `backend/.env.example` (introduced in commit `70a8141`) -> **Replaced with safe placeholders.**
2. `Nutricare KEY TO WORK.txt` (introduced in commit `77676f4`; contained `6` `supabase.com` and `3` `postgres(ql)://` URI matches) -> **Untracked from Git (`git rm --cached`) and added to `.gitignore`** (local file kept on disk).

- Tracked-file secret scan after remediation: **CLEAN (0 matches)**.
- Backend `pytest` after remediation + `NullPool` change: **`81 passed, 0 failed`** (`31.25s`).
- Normal non-force push succeeded: `70a8141..e105ba8 final/nutricare-ai -> final/nutricare-ai`.
- **History Rewrite Not Executed**: Because `70a8141` and `77676f4` remain in Git history, rotate the Supabase password immediately **before** running any history-scrubbing tool (`git filter-repo`) if you choose to rewrite remote history.

## Remaining User Actions Required to Go Live
1. **Confirm database password rotation** in Supabase (or create a free **Neon** staging PostgreSQL DB).
2. **Add `DATABASE_URL`** (plus `CHATBOT_SERVICE_URL`, `CHATBOT_SERVICE_KEY`, `ML_SERVICE_URL`, `ALLOWED_ORIGINS`) in Vercel Project Settings for `nutricare-main-backend` and redeploy/promote to production.
3. **Apply migrations `001`–`003`** against the clean staging database.
4. **Deploy `chatbot_service` and `ml_service` on Render** using existing `render.yaml` (`render` CLI/token not installed locally).
5. **Reconnect Nothing Phone (3a) Lite (`00257665J003095`)** over USB to build/install `cloudStaging` APK and test over mobile data.

## Clinical Safety Locks Preserved
- `clinical_use_allowed = false`
- `patient_facing_rag_allowed = false`
- `live_patient_ml_predictions_allowed = false`
- `ALLOW_SYNTHETIC_ML_RESEARCH_PROXY = "false"`
- `DB_SSLMODE = "require"`
