# 13 — Bugs Fixed Report

1. **Broken hardcoded paths in `start_nutricare_local.ps1`:** Original script pointed to non-existent `C:\Users\welcome\AndroidStudioProjects\Nutricare\backend`. Fixed in new `START_NUTRICARE_LOCAL.ps1` (with backup `start_nutricare_local.ps1.bak`) to auto-resolve relative to script directory and prefer `D:\AndroidStudioProjects\NutriCare_AI_Chatbot`.
2. **Unsafe port killing in stop logic:** Created `STOP_NUTRICARE_LOCAL.ps1` to stop **only** PIDs recorded by `START_NUTRICARE_LOCAL.ps1`, refusing to kill unrelated processes.
3. **PostgreSQL Ctrl+C interruption during concurrent shell tasks:** Documented and mitigated locally by running `postgres.exe` directly as a persistent foreground daemon on `127.0.0.1:55432`.
4. **Created full one-click local scripts:** `START_NUTRICARE_LOCAL.ps1`, `STOP_NUTRICARE_LOCAL.ps1`, `CHECK_NUTRICARE_LOCAL.ps1`, `INSTALL_NUTRICARE_MOBILE.ps1`.
