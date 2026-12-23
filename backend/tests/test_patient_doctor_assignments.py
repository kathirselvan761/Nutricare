"""End-to-end backend tests for the Patient-to-Doctor Assignment Module (Tests 1-15)."""

from __future__ import annotations

import uuid

from app.dependencies import hash_password
from app.models import Doctor, DoctorPatientAssignment, Notification, User


def _seed_user(db_session, *, role: str, name: str, email: str, password: str = "Pass!1234"):
    u = User(
        full_name=name,
        email=email.lower(),
        password_hash=hash_password(password),
        role=role,
        is_active=True,
    )
    db_session.add(u)
    db_session.flush()
    return u


def _seed_doctor(db_session, *, name: str, email: str, status: str = "approved", password: str = "DocPass!123"):
    u = _seed_user(db_session, role="doctor", name=name, email=email, password=password)
    d = Doctor(
        user_id=u.id,
        qualification="MBBS, MD",
        specialization="Clinical Nutrition",
        license_number=f"LIC-{uuid.uuid4().hex[:8]}",
        verification_status=status,
    )
    db_session.add(d)
    db_session.flush()
    return u, d


def test_complete_patient_doctor_assignment_lifecycle(client, db_session):
    tag = uuid.uuid4().hex[:6]
    admin_u = _seed_user(db_session, role="admin", name=f"Admin {tag}", email=f"adm-{tag}@nutricare.ai")
    pat_u = _seed_user(db_session, role="patient", name=f"Patient {tag}", email=f"pat-{tag}@nutricare.ai")
    doc1_u, doc1 = _seed_doctor(db_session, name=f"Dr One {tag}", email=f"doc1-{tag}@clinic.org", status="approved")
    doc2_u, doc2 = _seed_doctor(db_session, name=f"Dr Two {tag}", email=f"doc2-{tag}@clinic.org", status="approved")
    _, doc_pending = _seed_doctor(db_session, name=f"Dr Pend {tag}", email=f"pend-{tag}@clinic.org", status="pending")
    _, doc_rej = _seed_doctor(db_session, name=f"Dr Rej {tag}", email=f"rej-{tag}@clinic.org", status="rejected")
    db_session.commit()

    # TEST 1: Admin logs in
    r = client.post("/api/admin/login", json={"email": admin_u.email, "password": "Pass!1234"})
    assert r.status_code == 200, r.text
    admin_hdr = {"Authorization": f"Bearer {r.json()['access_token']}"}

    # Login patient and doctors
    pat_tok = client.post("/api/auth/login", json={"email": pat_u.email, "password": "Pass!1234"}).json()["access_token"]
    pat_hdr = {"Authorization": f"Bearer {pat_tok}"}
    doc1_tok = client.post("/api/doctors/login", json={"email": doc1_u.email, "password": "DocPass!123"}).json()["access_token"]
    doc1_hdr = {"Authorization": f"Bearer {doc1_tok}"}
    doc2_tok = client.post("/api/doctors/login", json={"email": doc2_u.email, "password": "DocPass!123"}).json()["access_token"]
    doc2_hdr = {"Authorization": f"Bearer {doc2_tok}"}

    # TEST 2 & 3: Admin views active patients & approved doctors
    r_pats = client.get(f"/api/admin/patients?search={tag}&filter=unassigned", headers=admin_hdr)
    assert r_pats.status_code == 200, r_pats.text
    assert any(p["patient_id"] == str(pat_u.id) for p in r_pats.json()["items"])

    r_docs = client.get("/api/admin/doctors/approved", headers=admin_hdr)
    assert r_docs.status_code == 200
    assert any(d["doctor_id"] == str(doc1.id) for d in r_docs.json())

    # TEST 10: Pending or rejected doctor cannot receive assignments
    assert client.post("/api/admin/assignments", json={"doctor_id": str(doc_pending.id), "patient_id": str(pat_u.id)}, headers=admin_hdr).status_code == 400
    assert client.post("/api/admin/assignments", json={"doctor_id": str(doc_rej.id), "patient_id": str(pat_u.id)}, headers=admin_hdr).status_code == 400

    # TEST 14: Unauthorized users cannot create assignments
    assert client.post("/api/admin/assignments", json={"doctor_id": str(doc1.id), "patient_id": str(pat_u.id)}, headers=pat_hdr).status_code == 403
    assert client.post("/api/admin/assignments", json={"doctor_id": str(doc1.id), "patient_id": str(pat_u.id)}, headers=doc1_hdr).status_code == 403

    # TEST 4 & 5: Admin assigns patient successfully & persisted in DB
    r_assign = client.post("/api/admin/assignments", json={"doctor_id": str(doc1.id), "patient_id": str(pat_u.id)}, headers=admin_hdr)
    assert r_assign.status_code == 200, r_assign.text
    a_data = r_assign.json()
    assert a_data["status"] == "active"
    assignment_id = a_data["assignment_id"]

    # Overview stats reflect active assignment
    r_ov = client.get("/api/admin/overview", headers=admin_hdr)
    assert r_ov.status_code == 200
    assert r_ov.json()["active_assignments"] >= 1
    assert r_ov.json()["assigned_patients"] >= 1

    # TEST 9: Duplicate assignment creates no duplicate records or notifications
    notif_count_before = db_session.query(Notification).filter(Notification.user_id == pat_u.id).count()
    r_dup = client.post("/api/admin/assignments", json={"doctor_id": str(doc1.id), "patient_id": str(pat_u.id)}, headers=admin_hdr)
    assert r_dup.status_code == 200
    assert r_dup.json()["assignment_id"] == assignment_id
    assert db_session.query(DoctorPatientAssignment).filter(DoctorPatientAssignment.doctor_id == doc1.id, DoctorPatientAssignment.patient_id == pat_u.id).count() == 1
    assert db_session.query(Notification).filter(Notification.user_id == pat_u.id).count() == notif_count_before

    # TEST 6: Doctor sees assigned patient
    r_dp = client.get("/api/doctors/patients", headers=doc1_hdr)
    assert r_dp.status_code == 200
    assert any(p["patient_id"] == str(pat_u.id) for p in r_dp.json())

    # TEST 7: Patient sees assigned doctor
    r_md = client.get("/api/patients/me/doctors", headers=pat_hdr)
    assert r_md.status_code == 200
    assert any(d["doctor_id"] == str(doc1.id) for d in r_md.json()["doctors"])

    # TEST 8: Doctor opens assigned patient health survey
    r_hs = client.get(f"/api/doctors/patients/{pat_u.id}/health-survey", headers=doc1_hdr)
    assert r_hs.status_code in (200, 404)

    # Admin sees doctor's assigned patients
    r_adp = client.get(f"/api/admin/doctors/{doc1.id}/patients", headers=admin_hdr)
    assert r_adp.status_code == 200
    assert r_adp.json()["active_patient_count"] == 1

    # TEST 11 & 12: Reassign patient to doc2 -> doc1 loses access
    r_re = client.patch(f"/api/admin/assignments/{assignment_id}/reassign", json={"new_doctor_id": str(doc2.id)}, headers=admin_hdr)
    assert r_re.status_code == 200, r_re.text
    assert r_re.json()["previous_status"] == "inactive"
    new_assignment_id = r_re.json()["assignment_id"]
    assert client.get(f"/api/doctors/patients/{pat_u.id}", headers=doc1_hdr).status_code == 403
    assert client.get(f"/api/doctors/patients/{pat_u.id}", headers=doc2_hdr).status_code == 200

    # TEST 13: Unassign preserves history (status='inactive') & revokes access
    r_un = client.patch(f"/api/admin/assignments/{new_assignment_id}/unassign", headers=admin_hdr)
    assert r_un.status_code == 200
    assert r_un.json()["status"] == "inactive"
    assert client.get(f"/api/doctors/patients/{pat_u.id}", headers=doc2_hdr).status_code == 403

    # History preserved with status='inactive'
    r_hist = client.get(f"/api/admin/assignments?patient_id={pat_u.id}&status=inactive", headers=admin_hdr)
    assert r_hist.status_code == 200
    assert len(r_hist.json()["items"]) == 2
