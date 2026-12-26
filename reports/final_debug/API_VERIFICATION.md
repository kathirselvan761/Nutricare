# API Verification — NutriCare AI

- `GET http://127.0.0.1:8011/health` → **200** `{"status":"healthy","database":"connected"}`
- `GET http://127.0.0.1:8019/api/v1/chatbot/ready` → **200** `{"status":"ready","gemini_configured":true,"model":"gemini-3.1-flash-lite","session_db_ok":true,"source_registry_ok":true,"eligible_rag_documents":0,"clinical_use_allowed":false,"patient_facing_rag_allowed":false,"live_ml_predictions_allowed":false}`
- `GET http://127.0.0.1:8020/health` → **200** `{"status":"healthy","total_models":3,"loaded_models":3,"failed_models":0,"clinical_use_allowed":false}`
- `GET http://127.0.0.1:8020/models` → **200** (`50` total input features across `food_recommendation`, `dietary_compliance`, `health_trend`)
- `GET http://127.0.0.1:8020/safety` → **200** (`mode=RESEARCH_ONLY`, `clinical_deployment=NOT APPROVED`, `clinical_use_allowed=false`)
- `GET http://127.0.0.1:8020/recommendation/health` → **200** `{"status":"READY","clinical_use_allowed":false,"research_mode":true}`
- Live E2E verification (`verify_live_stack.py`): **33 / 33 PASSED**.
- Unauthenticated `/api/ml/status` → **401**, pending doctor login → **403**, duplicate registration → **409**.
