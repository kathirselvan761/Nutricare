# 05 — Login and Auth Report

- **Synthetic Patient Register (`POST /api/auth/register`):** PASS (`200`, token issued)
- **Duplicate Registration (`POST /api/auth/register`):** PASS (`409 Conflict`)
- **Invalid Credentials (`POST /api/auth/login`):** PASS (`401 Unauthorized`)
- **Valid Login (`POST /api/auth/login`):** PASS (`200`)
- **Authenticated Profile (`GET /api/patients/me`):** PASS (`200`)
- **Unauthenticated ML Access (`GET /api/ml/status`):** PASS (`401 Unauthorized`)
- **Backend Auth & Session Pytest:** Covered in `backend` suite (`82/82 passed`).
