# NutriCare AI — Vercel Deployment Report

- **Date**: 2026-12-23
- **Vercel Account / Team**: `kathirselvanv-6152` / `kathirselvan-s-projects` (`team_CM7Nr3kZVlqGgnjw407Kpk2Q`, **Hobby Free Plan — `$0`**)
- **Project Name / ID**: `nutricare-main-backend` (`prj_D3agqHqA3ElXIpn1cwTdnzyTrevA`)
- **GitHub Repository**: `https://github.com/kathirselvan761/Nutricare.git` (`repoId: 1454296344`, **public**)
- **Branch Deployed**: `final/nutricare-ai` (`70a814159da8415134458e31f49b5bafce8934eb`)
- **Deployment ID**: `dpl_AeoaCNxGy4Pg1c8u9PcCgH4Z5NM1` (`READY`, built in **`8s`**, Python `3.12`, `uv 0.13.9`)
- **Live HTTPS URL**: `https://nutricare-main-backend.vercel.app`
- **Deployment URL**: `https://nutricare-main-backend-eyym8l4b6-kathirselvan-s-projects.vercel.app`

## Critical Security Alert (Action Required Immediately)
`kathirselvan761/Nutricare` is a **PUBLIC** GitHub repository (`"private": false`). Commit **`70a8141`** on `origin/final/nutricare-ai` added a **Supabase PostgreSQL host, username, and plaintext password** inside `backend/.env.example`.
- **Rotate that database password immediately in Supabase.**
- Remove those credentials from `backend/.env.example` and scrub `70a8141` from Git history.
- We **intentionally did not** configure that exposed credential in Vercel.

## Live Runtime Verification
- `GET https://nutricare-main-backend.vercel.app/` -> `500`
- `GET https://nutricare-main-backend.vercel.app/health` -> `500`
- **Vercel Runtime Log Root Cause (Exact)**:
  `RuntimeError: Missing database environment variables: DB_USER, DB_PASSWORD, DB_HOST` (in `app/database.py:40`).
- **Interpretation**: The Vercel FastAPI build, dependency installation, Python `3.12` runtime, and routing are all working cleanly. Once you provision a fresh staging PostgreSQL database (Neon or rotated Supabase) and set `DATABASE_URL` (plus `CHATBOT_SERVICE_URL`, `CHATBOT_SERVICE_KEY`, `ML_SERVICE_URL`, `ALLOWED_ORIGINS`) in the Vercel Project Settings, redeploy to bring `/health` to `200 OK`.

## Local Fixes Ready to Push (Not Yet Pushed)
- `backend/vercel.json` — explicit `@vercel/python` config.
- `backend/app/database.py` — automatic `NullPool` when `VERCEL` is set (`SERVERLESS_NULLPOOL_OK`, `81/81` backend `pytest` passed).

## Clinical Safety Locks Preserved
- `ALLOW_SYNTHETIC_ML_RESEARCH_PROXY = "false"` (set in Vercel env)
- `DB_SSLMODE = "require"` (set in Vercel env)
- `clinical_use_allowed = false`
- `patient_facing_rag_allowed = false`
- `live_patient_ml_predictions_allowed = false`
