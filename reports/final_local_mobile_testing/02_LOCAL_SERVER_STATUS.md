# 02 — Local Server Status

| Service | Address | Health Status | Key Verified Fields |
|---|---|---|---|
| Isolated PostgreSQL 16.16 | `127.0.0.1:55432/nutricare_test` | PASS | 19 public tables intact, persistent daemon |
| ML & Recommendation Service | `http://127.0.0.1:8020` | PASS | `status=healthy`, `loaded_models=3/3`, `failed_models=0`, `clinical_use_allowed=false`, `/recommendation/health`=`READY` |
| Chatbot Service | `http://127.0.0.1:8019` | PASS | `status=ready`, `gemini_configured=true`, `model=gemini-3.1-flash-lite`, `session_db_ok=true`, `source_registry_ok=true`, `clinical_use_allowed=false` |
| Main FastAPI Backend | `http://127.0.0.1:8011` | PASS | `status=healthy`, `database=connected` |
| ADB Reverse Tunnel | `00257665J003095` | PASS | `UsbFfs tcp:8011 tcp:8011` |
