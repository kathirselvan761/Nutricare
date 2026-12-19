# NutriCare AI — Repository Security Audit Report

## Scope
Audited tracked, modified, untracked, and staged files across:
- `C:\Users\welcome\AndroidStudioProjects\Nutricare`
- `C:\Users\welcome\AndroidStudioProjects\NutriCare_AI_Chatbot`
- `D:\NutriCare_AI_ML`

## Sensitive Files Identified Locally (All Excluded from Git)
| File | Action |
|---|---|
| `Nutricare\backend\.env` (`146` bytes) | Excluded by hardened `.gitignore` (`.env`) |
| `NutriCare_AI_Chatbot\.env` (`454` bytes) | Not copied to `chatbot_service/`; excluded by `.gitignore` |
| `NutriCare_AI_Chatbot\data\nutricare_chatbot.sqlite3` (`45,056` bytes) | Not copied; excluded (`*.sqlite*`) |
| `NutriCare_AI_Chatbot\reports\step42_e2e\e2e_chatbot_sessions.sqlite3` (`45,056` bytes) | Not copied; excluded (`*.sqlite*`) |
| `NutriCare_AI_Chatbot\models\embeddings\multilingual_minilm_l12_v2\model.safetensors` (`448.84 MB`) | Not copied; excluded (`*.safetensors`) |
| `D:\NutriCare_AI_ML\data\{raw,cleaned,features,ml_ready,splits}\*.csv` (up to `1.05 GB`) | Not copied into `ml_service/` |

## Hardcoded Secret Pattern Scan
Scanned `*.py, *.kt, *.kts, *.xml, *.yaml, *.yml, *.json, *.md, *.sql, *.properties, *.example` (excluding `.env`, `build/`, `venv/`, `.venv*/`, `__pycache__/`) for:
- Google API Keys (`AIza...`)
- OpenAI Keys (`sk-...`)
- GitHub PATs (`ghp_...`, `github_pat_...`)
- PostgreSQL URIs with credentials
- Private key headers (`BEGIN ... PRIVATE KEY`)
- JWT tokens (`eyJ...`)

**Observed Result**: `TOTAL_SECRET_HITS=1` — verified as a placeholder example in `backend/.env.production.example` line 4 (`postgresql+psycopg://<db_user>:<db_password>@<db_host>:5432/<db_name>`). **Zero real credentials found.**

## Pre-Commit Staged Verification
Before committing `09cdacb78ecbdb1fc5d7d8777136962d92bb31e3` on `feature/cloud-deployment`, verified zero staged files matched `.env`, `*.sqlite*`, `*.db`, `*.jks`, `*.keystore`, `*.pem`, `*.key`, `app/build/`, `*.apk`, `*.aab`, `venv/`, `.venv*/`, or `*.safetensors`.

## `.gitignore` Hardening Applied
Updated `Nutricare/.gitignore` to explicitly exclude `.env`, `.env.*` (keeping `.example` templates), `*.jks`, `*.keystore`, `*.pem`, `*.key`, `*.p12`, `firebase*.json`, `service-account*.json`, `venv/`, `.venv*/`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, `*.db`, `*.sqlite*`, `*.log`, embedding weights, `app/build/`, `*.apk`, and `*.aab`.
