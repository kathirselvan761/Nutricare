# Medical RAG Knowledge Governance Status Report

- `eligible_rag_documents`: **0** (all candidate medical corpus chunks remain in non-clinical `candidate_review` / research-only governance until clinical approval is granted).
- Live `/api/v1/chatbot/ready` and chat responses enforce `patient_facing_rag_allowed = false` and `clinical_use_allowed = false`.
- Note: Historical standalone STEP 11 script `verify_ml_research_integration.py` reports `71/73` (`Expected OpenAPI operations only: FAIL`) because newer chatbot session, readiness, and RAG endpoints were added after STEP 11.
