# 03 - Service Health

| Service | Port | Endpoint | Status | Notes |
| --- | --- | --- | --- | --- |
| Main FastAPI Backend | `8011` | `http://127.0.0.1:8011/health` | `PASS` | `{"status":"healthy","database":"connected"}` |
| ML & Recommendation Service | `8020` | `http://127.0.0.1:8020/health` | `PASS` | 3/3 models loaded (`food_recommendation`, `dietary_compliance`, `health_trend`); `clinical_use_allowed: false` |
| Recommendation Engine | `8020` | `http://127.0.0.1:8020/recommendation/health` | `PASS` | `{"status":"READY","clinical_use_allowed":false,"research_mode":true}` |
| AI Chatbot Service | `8019` | `http://127.0.0.1:8019/api/v1/chatbot/ready` | `BLOCKED` (degraded) | `session_db_ok: true`, `source_registry_ok: true`, `gemini_configured: false` (`GEMINI_API_KEY` not configured) |
| Isolated Local PostgreSQL | `55432` | `127.0.0.1:55432` | `INTENTIONALLY DISABLED` | Active DB is `backend/.env` PostgreSQL (`aws-1-ap-south-1.pooler.supabase.com:5432`) |
