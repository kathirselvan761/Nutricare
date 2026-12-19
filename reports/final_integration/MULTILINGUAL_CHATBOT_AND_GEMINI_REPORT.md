# Multilingual Chatbot & Gemini Timeout/Fallback Report

- `NutriCare_AI_Chatbot` `.venv312` `pip check`: clean; `pytest tests/ -q --strict-markers --strict-config`: **2,223 passed, 0 failed**.
- `GeminiService` configured with bounded `HttpOptions(timeout=12_000, retry_options=HttpRetryOptions(attempts=1))` falling back safely to verified EN/Tamil/Tanglish educational responses when upstream LLM stalls or is offline.
- Physical Redmi 12 5G UI verified EN (`What is diabetes?`), Tamil Unicode (`சர்க்கரை நோய் என்றால் என்ன?`), and Tanglish (`Diabetes na enna?`) inside `LivePhysicalDeviceIntegrationTest`, persisting 6 messages in session history, plus emergency escalation (`Severe chest pain right now`) and prompt-injection/API-key non-leakage in live integration checks.
