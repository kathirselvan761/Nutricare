# Memory & Latency Measurement Report

## Integrated Backend Process WorkingSet RSS (Observed on Local Stack)
- Main Backend (`8011`): `65.76 MB`
- Chatbot Service (`8019`, BM25 mode): `114.41 MB`
- ML & Recommendation (`8020`, 3 models loaded): `116.32 MB`
- Isolated PostgreSQL (`55432`): `21.44 MB`
- Total Backend Footprint: `317.93 MB`

## Mobile App Memory (`d30b08750bd7`)
- `dumpsys meminfo com.example.nutricare` cold launch: `TOTAL PSS = 170,754 KB`, `TOTAL RSS = 271,932 KB`, `ZERO_CRASHES`.

## Observed Live API Latencies (`98`-check run)
- `GET /health`: median `26.75 ms`
- `POST /api/auth/login`: median `306.68 ms`
- `POST /api/nutrition/explain-disease` (13 calls): median `248.51 ms`, max `277.04 ms`
- `POST /api/nutrition/complete-analysis` (3 calls): median `613.98 ms`, max `635.08 ms`
- `POST /api/ml/research/predict/all`: `285.98 ms`
- `POST /api/v1/chatbot/sessions/{id}/messages` (5 turns): median `482.78 ms`, max `2949.68 ms`
