# NutriCare AI — Admin Approval & Rejection Test Report

- **Execution Timestamp (UTC)**: `2026-12-18T17:25:53Z`
- **Verification Run Tag**: `dw14753`
- **Physical Testing Device**: Xiaomi Redmi 12 5G (`23076RN4BI`), serial `d30b08750bd7`, Android `15` (API `35`)
- **Backend Endpoints Covered**:
  - `POST /api/admin/login`
  - `GET /api/admin/doctors/pending`
  - `GET /api/admin/doctors/approved`
  - `GET /api/admin/doctors/{doctor_id}`
  - `POST /api/admin/doctors/{doctor_id}/approve`
  - `POST /api/admin/doctors/{doctor_id}/reject`
  - `POST /api/admin/assignments`

## 1. Admin Portal Physical UI Workflow (`d30b08750bd7`)
1. **Invalid Admin Login Guard**: Entered wrong admin password on `AdminLoginScreen` -> displayed `"Invalid..."` error card (`401`) without saving session.
2. **Valid Admin Login & Pending Queue**: Logged in with synthetic local test admin `admin-dw14753@nutricare.ai` -> navigated to `ADMIN DASHBOARD` (`Pending Doctor Approvals`) -> verified both newly registered synthetic doctors (`Dr. Priya Sharma dw14753` and `Dr. Karthik Raja dw14753`) appeared in the pending list.
3. **Reject Doctor Flow (Newly Implemented & Verified on Phone)**:
   - Opened `DoctorDetailsScreen` for `Dr. Karthik Raja dw14753` (`STATUS: PENDING`).
   - Tapped **`Reject Doctor`** -> confirmed **`Confirm Rejection`** in `AlertDialog`.
   - Verified `POST /api/admin/doctors/{id}/reject` returned `200 OK`, badge switched to **`STATUS: REJECTED`**, and card message confirmed rejected status.
   - Verified `Dr. Karthik Raja dw14753` remained excluded from `ApprovedDoctorsScreen` (`View Approved Doctors List`).
4. **Approve Doctor Flow**:
   - Opened `DoctorDetailsScreen` for `Dr. Priya Sharma dw14753` (`STATUS: PENDING`).
   - Tapped **`Approve Doctor`** -> confirmed **`Confirm Approval`** in `AlertDialog`.
   - Verified `POST /api/admin/doctors/{id}/approve` returned `200 OK`, badge switched to **`STATUS: APPROVED`**.
   - Opened `View Approved Doctors List` and verified `Dr. Priya Sharma dw14753` appeared.
5. **Admin Logout**: Tapped TopAppBar `Logout`, verified session cleared (`hasValidSession() == false`) and returned to `Login`.

## 2. Isolated PostgreSQL & Negative Security Verification
Direct queries on `127.0.0.1:55432 / nutricare_test` and live API checks against `http://127.0.0.1:8011` verified:

| Check | Result |
|---|---|
| PostgreSQL `doctors` row for Doctor 1 (`24ea4653-4b4a-47a6-abfa-9fb123240424`) | `verification_status = 'approved'`, `users.role = 'doctor'` |
| PostgreSQL `doctors` row for Doctor 2 (`e92aaa11-5c1f-4ccf-8927-5c3c05fb60ec`) | `verification_status = 'rejected'`, `users.role = 'doctor'` |
| Duplicate approval (`POST /api/admin/doctors/{doc1_id}/approve`) | `409 Conflict` |
| Duplicate rejection (`POST /api/admin/doctors/{doc2_id}/reject`) | `409 Conflict` |
| Reject already approved doctor (`POST /api/admin/doctors/{doc1_id}/reject`) | `409 Conflict` |
| Patient token calling `/approve` or `/reject` | `403 Forbidden` |
| Unauthenticated call to `/approve` or `/reject` | `401 Unauthorized` |

## 3. Physical Network Outage & Recovery Test (`test3`)
- Opened pending synthetic doctor `Dr. Network Test dw14753` on `DoctorDetailsScreen` on Redmi 12 5G.
- Dropped USB tunnel via `adb -s d30b08750bd7 reverse --remove tcp:8011` while keeping app open, and tapped `Approve Doctor` -> `Confirm Approval`.
- App caught connection failure cleanly, rendered error card + **`Retry`** button without crashing.
- Restored `adb -s d30b08750bd7 reverse tcp:8011 tcp:8011`, tapped **`Retry`** -> reloaded `STATUS: PENDING` cleanly -> tapped `Approve Doctor` -> confirmed approval -> reached `STATUS: APPROVED` (`200 OK`) and persisted `approved` in PostgreSQL.

## 4. Automated Test Coverage
- **Backend**: `tests/test_admin_auth.py` (`4 passed`), `tests/test_doctor_approval.py` (`7 passed`)
- **Android Unit Tests**: `AdminAuthIntegrationTest` (`3 passed`), `DoctorApprovalIntegrationTest` (`4 passed`)
- **Physical Device Instrumentation**: `DoctorWorkflowPhysicalDeviceTest` `test1`, `test3` (`PASS`)
