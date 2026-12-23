# NutriCare AI — Full Application Audit

- **Date**: 2026-12-23
- **Workspace**: `D:\AndroidStudioProjects\Nutricare`
- **Branch / Commit**: `final/nutricare-ai` (`e105ba86cf9d5798d037cf722a726f659acf8b57`)
- **Device**: Nothing Phone (3a) Lite (`A001T`, serial `00257665J003095`, Android `16` / API `36`, Nothing OS `4.1`)

## Architecture & Actual Ports Verified
| Component | Implementation | Actual Port / Path | Status |
|---|---|---|---|
| Android App | Kotlin / Jetpack Compose / Retrofit / OkHttp | `com.example.nutricare` (`app/`) | `PASS` |
| Main FastAPI Backend | Python `3.11`, SQLAlchemy `2.1`, psycopg `3` | `http://127.0.0.1:8011` (`backend/app/main.py`) | `PASS` |
| Isolated Local PostgreSQL | PostgreSQL `16.16` | `127.0.0.1:55432` (`nutricare_test`) | `PASS` |
| AI Chatbot Service | FastAPI + Gemini (`gemini-3.1-flash-lite`) | `http://127.0.0.1:8019` (`17` routes; uses `/api/v1/chatbot/sessions/{id}/messages`) | `PASS` |
| ML & Recommendation Service | FastAPI + `3` `.joblib` models (`50` features) | `http://127.0.0.1:8020` (`ml_service/deployment/main.py`) | `PASS` |

Note: Actual configured ports are **`8019`** (Chatbot) and **`8020`** (ML), rather than `8012`/`8013`.
