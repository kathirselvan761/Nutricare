# NutriCare AI — Doctor Registration & Login Test Report

- **Execution Timestamp (UTC)**: `2026-12-18T17:25:53Z`
- **Verification Run Tag**: `dw14753`
- **Physical Testing Device**: Xiaomi Redmi 12 5G (`23076RN4BI`), serial `d30b08750bd7`, Android `15` (API `35`)
- **Database Target**: Isolated local PostgreSQL 16.16 (`127.0.0.1:55432 / nutricare_test`)
- **Artifact**: [`doctor_workflow_physical_verification.json`](file:///C:/Users/welcome/AndroidStudioProjects/Nutricare/reports/final_integration/doctor_workflow_physical_verification.json)

## 1. Doctor Registration Flow (Physical Mobile UI + PostgreSQL)
- **Test Class**: `DoctorWorkflowPhysicalDeviceTest#test1_doctorRegister_pendingLoginBlock_andAdminApproveRejectUi`
- **Synthetic Accounts Tested**:
  - Doctor 1 (Approved path): `doc1-dw14753@clinic.org` (`MED-1-dw14753`)
  - Doctor 2 (Rejected path): `doc2-dw14753@clinic.org` (`MED-2-dw14753`)
- **Verified Behaviors**:
  1. Navigated to `DoctorRegistrationScreen` via `Register Doctor`, submitted both doctor registrations via real mobile form inputs (`POST /api/doctors/register` -> `200 OK`).
  2. Verified `Application Submitted (PENDING)` confirmation card rendered on mobile after registration.
  3. Verified `DoctorRegistrationViewModel.resetForm()` clears all fields and banners when navigating back, allowing sequential registrations cleanly.
  4. Verified PostgreSQL persisted `users` (`role = 'doctor'`) and `doctors` rows with initial `verification_status = 'pending'`.

## 2. Doctor Login, Role Mapping & Session Guards
| Test Case | Scenario | Expected Result | Observed Mobile & Backend Result | Status |
|---|---|---|---|---|
| Wrong Credentials | `doc1-dw14753@clinic.org` with invalid password on `DoctorLoginScreen` | `401` error banner, no session | Displayed `Invalid...` error card (`HTTP 401`) | PASS |
| Pending Doctor Login | `doc1-dw14753@clinic.org` while `verification_status = 'pending'` | `403` blocked from dashboard, shows `DoctorApprovalPendingScreen` | Navigated to `Doctor Account Pending Approval`; `DOCTOR DASHBOARD` absent; `hasValidSession() == false`; `"Return to Login"` cleanly returned to `Doctor Sign In` | PASS |
| Rejected Doctor Login | `doc2-dw14753@clinic.org` after admin rejection (`verification_status = 'rejected'`) | `403` with distinct rejected message; not misrouted as pending | `POST /api/doctors/login` returned `403` (`"Doctor registration was rejected by admin"`); mobile UI displayed error banner with `"rejected"`, stayed off `DoctorApprovalPendingScreen` and `DoctorDashboardScreen` | PASS |
| Approved Doctor Login | `doc1-dw14753@clinic.org` after admin approval | `200` bearer token, `role = 'doctor'`, navigates to dashboard | Navigated to `DOCTOR DASHBOARD • APPROVED`; `DoctorProfileScreen` showed `Verification: approved` | PASS |
| App Restart Persistence | Closed `ActivityScenario` keeping `SessionManager` intact, relaunched `MainActivity` | Refreshes `/api/doctors/me` and restores dashboard if approved | Relaunched directly to `DOCTOR DASHBOARD • APPROVED` after `GET /api/doctors/me -> 200 OK` | PASS |
| Revoked Doctor on Restart | `Doctor 4` (`doc4-dw14753@clinic.org`) logged in, then DB updated to `rejected` + session revoked, app restarted | `/api/doctors/me` fails (`401`/`403`), local session cleared, redirects out of dashboard | `GET /api/doctors/me` returned `401`; app redirected cleanly to `LoginScreen` with `hasValidSession() == false` | PASS |

## 3. Automated Regression Coverage
- **Backend (`pytest`)**: `tests/test_doctor_approval.py` (`7 passed`) and `tests/test_doctor_portal.py` (`5 passed`)
- **Android JVM (`testDebugUnitTest`)**: `DoctorPortalIntegrationTest` (`4 passed`, `0 failed`)
- **Physical Device (`d30b08750bd7`)**: `DoctorWorkflowPhysicalDeviceTest` `test1`, `test2`, `test4` (`PASS`)
