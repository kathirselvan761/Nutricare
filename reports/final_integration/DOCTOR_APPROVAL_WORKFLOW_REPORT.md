# Doctor Registration & Review Approval Workflow Report

Verified live end-to-end against PostgreSQL `55432` and Main Backend `8011`:
- New Doctor registers with `verification_status = pending`; `POST /api/doctors/login` rejected with `403`.
- After Admin approval and patient assignment, Doctor views assigned Patient A health survey, diet survey, and food analysis (`200`), while unassigned Patient B access is blocked (`403`).
- All three clinician review decisions tested: `approve` -> `APPROVED_FOR_EDUCATIONAL_REVIEW` (`patient_release_allowed = true`, `clinical_use_allowed = false`), `request_modification` -> `MODIFICATION_REQUESTED`, `reject` -> `REJECTED_BY_DOCTOR`. Duplicate decision blocked with `409`.
