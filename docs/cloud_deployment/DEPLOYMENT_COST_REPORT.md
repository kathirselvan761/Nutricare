# NutriCare AI — Deployment Cost & Reliability Report

## Planned Free-Tier Staging Profile (`render.yaml`)
| Resource | Plan | RAM Limit | Notes |
|---|---|---|---|
| `nutricare-main-backend` | Free | 512 MB | Spins down after idle period (cold start ~30–60s) |
| `nutricare-ai-chatbot-bm25` | Free | 512 MB | Uses `requirements-cloud-bm25.txt` (`~105.92 MB` measured RSS locally; fits comfortably) |
| `nutricare-ml-recommendation-staging` | Free | 512 MB | `ml_service` runtime is `3.31 MB` on disk (`~116.32 MB` measured RSS locally) |
| `nutricare-postgres-staging` | Free | Managed | Free Render PostgreSQL expires after retention window; backup/upgrade required for long-term persistence |

## Cost Policy
- **Monthly Cost Activated**: **\$0.00** (no paid subscriptions were activated).
- All Blueprint resources are pinned to `plan: free`.
- Before moving beyond research staging, evaluate Render paid Starter instances for always-on latency (no cold starts) and persistent managed PostgreSQL.
- Android `RetrofitClient.kt` already sets `connectTimeout = 15s`, `readTimeout = 45s`, `callTimeout = 60s`, and evicts stale idle keep-alive sockets (`ConnectionPool(0, 1, MILLISECONDS)`), reducing cold-start/proxy timeout errors.
