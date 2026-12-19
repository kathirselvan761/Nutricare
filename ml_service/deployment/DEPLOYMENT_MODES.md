# Render Deployment Profiles for NutriCare AI Ecosystem

## 1. Existing ML & Recommendation Backend (`D:\NutriCare_AI_ML\deployment\render.yaml`)
- Serves `/health`, `/models`, `/models/{model_name}`, `/safety`, `/predict/*` (disabled by default via `ENABLE_RESEARCH_PREDICTIONS=false`), and `/recommendation/*` (disabled by default via `ENABLE_RECOMMENDATION_RESEARCH=false`).
- Keep `clinical_use_allowed = False` and research API keys externalized cleanly via Render environment secrets.

## 2. Chatbot Lightweight BM25 Mode (`NutriCare_AI_Chatbot/render_lightweight_bm25.yaml`)
- Designed for **Render Free Tier (512 MB RAM)** (`RAG_RETRIEVAL_MODE=bm25_lightweight`).
- Avoids loading PyTorch CPU + `paraphrase-multilingual-MiniLM-L12-v2` into RAM (~`105.92 MB` measured RSS vs `640.81 MB` peak).

## 3. Chatbot Full Hybrid RAG Mode (`NutriCare_AI_Chatbot/render_full_hybrid.yaml`)
- Designed for **>= 2 GB RAM instances** (`plan: standard`, `RAG_RETRIEVAL_MODE=hybrid_gloss`) running full FAISS `IndexFlatIP` + BM25 + cross-lingual gloss retrieval.
- Do not enable patient-facing RAG until human clinical approval promotes candidate sources (`eligible_production_documents > 0`).
