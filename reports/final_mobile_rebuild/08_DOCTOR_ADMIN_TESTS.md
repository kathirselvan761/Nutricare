# 08 - Doctor and Admin Tests

| Workflow Step | Result | Evidence |
| --- | --- | --- |
| Doctor Registration (`POST /api/doctors/register`) | `PASS` | HTTP `200` (2 synthetic doctors created) |
| Pending Doctor Login Blocked | `PASS` | HTTP `403` |
| Admin Login (`POST /api/admin/login`) | `PASS` | HTTP `200` |
| Admin Doctor Approval (`POST /api/admin/doctors/{id}/approve`) | `PASS` | HTTP `200` |
| Admin Doctor Rejection (`POST /api/admin/doctors/{id}/reject`) | `PASS` | HTTP `200` |
| Rejected Doctor Login Blocked | `PASS` | HTTP `403` |
| Approved Doctor Login (`POST /api/doctors/login`) | `PASS` | HTTP `200` |
| Patient Assignment (`POST /api/admin/assignments`) | `PASS` | HTTP `200` |
| Doctor Patient List / Detail / Surveys / Food Analysis | `PASS` | All 5 endpoints returned HTTP `200` |
| Doctor Review Decision (`POST /api/doctors/reviews/{id}/decision`) | `PASS` | HTTP `200` (`approve`), generated patient notification |
| Patient RBAC Denial on Admin & Doctor APIs | `PASS` | Both `/api/admin/doctors/pending` and `/api/doctors/patients` returned HTTP `403` |
| Doctor Login UI on Physical Device | `PASS` | Verified `19_doctor_login.png` |
