# NutriCare AI — Cloud API Verification Report

## Observed Live HTTPS Check
| Endpoint | Status | Observed Result |
|---|---|---|
| `https://nutricare-new-ml-model.onrender.com/health` | `200 OK` | `{"status":"healthy","project":"NutriCare AI","total_models":3,"loaded_models":3,"failed_models":0,"clinical_use_allowed":false}` |
| `https://nutricare-new-ml-model.onrender.com/recommendation/health` | `404 Not Found` | Confirms existing live ML service does not yet include the unified recommendation engine routes |

## Pending Cloud Deployments (Not Yet Live)
The following services are configured in root [`render.yaml`](file:///C:/Users/welcome/AndroidStudioProjects/Nutricare/render.yaml) and tested locally, but **not yet deployed** because GitHub push to `kathirselvan-42/Nutricare` returned `403` and Render CLI/auth is not present locally:
- `nutricare-main-backend` (`/health`, auth, patient, doctor, admin, reviews, notifications, proxies)
- `nutricare-ai-chatbot-bm25` (`/api/v1/chatbot/ready`, sessions, multilingual EN/TA/Tanglish)
- `nutricare-ml-recommendation-staging` (`/health`, `/recommendation/health`, synthetic inference)

No unverified cloud URLs are reported as passing. Once deployed, verify all endpoints over HTTPS and update this report with actual response codes and latencies.
