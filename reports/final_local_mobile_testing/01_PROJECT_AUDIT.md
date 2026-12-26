# 01 — Project Audit

- **Date:** 2026-12-24
- **Mode:** Strict Local Development Mode (no Render/Vercel deploy, no Supabase edits, no git push/merge/reset)
- **Android Project:** `D:\AndroidStudioProjects\Nutricare` (git HEAD `d7e7180`)
- **Main FastAPI Backend:** `D:\AndroidStudioProjects\Nutricare\backend`
- **ML Project:** `D:\NutriCare_AI_ML` (git HEAD `e6e110f`)
- **Chatbot Service (Active):** `D:\AndroidStudioProjects\NutriCare_AI_Chatbot` (git HEAD `7b47326`, identical 278 files to `C:` copy)
- **Java Runtime:** OpenJDK `25.0.4` (`C:\Program Files\Android\Android Studio\jbr`)
- **Python Environments:** All 3 venvs passed `pip check` with **0 broken requirements**:
  - Backend: `D:\AndroidStudioProjects\Nutricare\backend\venv\Scripts\python.exe`
  - ML: `D:\NutriCare_AI_ML\.venv\Scripts\python.exe`
  - Chatbot: `D:\AndroidStudioProjects\NutriCare_AI_Chatbot\.venv312\Scripts\python.exe`
- **Source Code Scan:** Zero `TODO`, `FIXME`, `NotImplementedError`, hardcoded `render.com`, or hardcoded `vercel.app` URLs found in Android or backend source code.
- **Root Cause of Previous Hostname Error:** `com.example.nutricare.staging` (`cloudStaging`) was installed pointing to cloud staging URL. Local debug build `com.example.nutricare` uses `BuildConfig.BASE_URL = "http://127.0.0.1:8011/"` with localhost-only cleartext enabled in `app/src/debug/res/xml/network_security_config.xml`.
