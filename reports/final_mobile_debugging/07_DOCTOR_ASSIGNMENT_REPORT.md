# 07 — Doctor & Patient Assignment Report

- **Implemented locally & committed in `d7e7180`**: `GET /api/admin/patients`, `GET /api/admin/assignments`, `GET /api/admin/doctors/{doctor_id}/patients`, `PATCH /api/admin/assignments/{id}/reassign`, `PATCH /api/admin/assignments/{id}/unassign`, `GET /api/patients/me/doctors`, plus Android screens `PatientManagementScreen`, `AssignPatientScreen`, `ManageAssignmentsScreen`, `MyDoctorScreen`.
- **Verification**: `test_patient_doctor_assignments.py` **PASS** (included in `82/82` backend `pytest`).
- **Cloud Status**: Production alias (`e105ba8`) does **not** yet have these new routes — promote `d7e7180` (or latest branch) on Vercel after review.
