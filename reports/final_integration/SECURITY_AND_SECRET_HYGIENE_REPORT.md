# Security & Secret Hygiene Verification Report

- APK secret scan (`scan_apk_security.py`): `0` embedded keys (`AIza`, `CHATBOT_SERVICE_KEY`, `ML_RESEARCH_API_KEY`, `SUPABASE_KEY`).
- Main manifest enforces `android:usesCleartextTraffic="false"`; local `127.0.0.1` / `localhost` / `10.0.2.2` cleartext exception exists solely inside `app/src/debug/res/xml/network_security_config.xml`.
- Session revocation verified (`401` post-logout across Patient, Doctor, Admin).
- Cross-patient session (`404`), survey (`403`), notification (`403`), and unassigned patient (`403`) isolation verified live.
