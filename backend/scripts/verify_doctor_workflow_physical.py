"""Physical mobile end-to-end orchestrator & PostgreSQL verifier for Doctor workflow.

Executes real Compose UI instrumentation suites on the connected physical Android device
paired with direct isolated PostgreSQL (127.0.0.1:55432 / nutricare_test) inspection,
negative security/RBAC checks, real network-cut approval recovery, and Logcat/server logging.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from sqlalchemy import create_engine, text

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
REPORT_DIR = REPO_ROOT / "reports" / "final_integration"
SCREENSHOT_DIR = REPORT_DIR / "mobile_doctor_screenshots"

sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(BACKEND_DIR / "scripts"))

from app.dependencies import hash_password  # noqa: E402
from verify_local_pg_migrations import ensure_pg_cluster_running  # noqa: E402

ADB_EXE = Path(os.environ.get("LOCALAPPDATA", "")) / "Android" / "Sdk" / "platform-tools" / "adb.exe"


def _resolve_device_serial() -> str:
    env_serial = os.environ.get("NUTRICARE_DEVICE_SERIAL", "").strip()
    if env_serial:
        return env_serial
    proc = subprocess.run([str(ADB_EXE), "devices"], capture_output=True, text=True, check=False, timeout=15)
    connected = []
    for line in proc.stdout.splitlines()[1:]:
        parts = line.strip().split()
        if len(parts) >= 2 and parts[1] == "device":
            connected.append(parts[0])
    if len(connected) == 1:
        return connected[0]
    if not connected:
        raise RuntimeError("No authorized Android device detected. Connect a device or set NUTRICARE_DEVICE_SERIAL.")
    raise RuntimeError(f"Multiple Android devices detected ({', '.join(connected)}). Set NUTRICARE_DEVICE_SERIAL explicitly.")


DEVICE_SERIAL = _resolve_device_serial()
BASE_URL = os.environ.get("NUTRICARE_BASE_URL", "http://127.0.0.1:8011")


def run_adb(*args: str, check: bool = True, timeout: int = 120) -> subprocess.CompletedProcess[str]:
    cmd = [str(ADB_EXE), "-s", DEVICE_SERIAL, *args]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=timeout)
    if check and proc.returncode != 0:
        raise RuntimeError(f"ADB command failed ({proc.returncode}): {' '.join(cmd)}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
    return proc


def capture_screenshot(filename: str) -> str:
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = SCREENSHOT_DIR / filename
    cmd = [str(ADB_EXE), "-s", DEVICE_SERIAL, "exec-out", "screencap", "-p"]
    proc = subprocess.run(cmd, capture_output=True, check=False, timeout=15)
    if proc.returncode == 0 and proc.stdout:
        out_path.write_bytes(proc.stdout)
        return str(out_path)
    return ""


def seed_synthetic_user(conn, *, full_name: str, email: str, password: str, role: str, license_no: str | None = None, verification_status: str | None = None) -> tuple[str, str | None]:
    pw_hash = hash_password(password)
    row = conn.execute(
        text(
            """
            INSERT INTO users (full_name, email, password_hash, role, is_active)
            VALUES (:full_name, :email, :password_hash, :role, true)
            RETURNING id::text
            """
        ),
        {"full_name": full_name, "email": email.lower(), "password_hash": pw_hash, "role": role},
    ).fetchone()
    user_id = row[0]
    doctor_id = None
    if role == "doctor":
        drow = conn.execute(
            text(
                """
                INSERT INTO doctors (user_id, qualification, specialization, license_number, verification_status)
                VALUES (CAST(:user_id AS uuid), :qual, :spec, :lic, :vstatus)
                RETURNING id::text
                """
            ),
            {
                "user_id": user_id,
                "qual": "MBBS, MD (Nutrition)",
                "spec": "Clinical Dietetics",
                "lic": license_no,
                "vstatus": verification_status or "pending",
            },
        ).fetchone()
        doctor_id = drow[0]
    return user_id, doctor_id


def run_instrument_test(method_name: str, extras: dict[str, str], timeout: int = 240) -> tuple[bool, str]:
    remote_parts = [
        "am", "instrument", "-w", "-r", "--user", "0",
        "-e", "class", f"com.example.nutricare.DoctorWorkflowPhysicalDeviceTest#{method_name}",
    ]
    for k, v in extras.items():
        remote_parts.extend(["-e", str(k), str(v)])
    remote_parts.append("com.example.nutricare.test/androidx.test.runner.AndroidJUnitRunner")
    remote_cmd = " ".join(shlex.quote(p) for p in remote_parts)
    cmd = [str(ADB_EXE), "-s", DEVICE_SERIAL, "shell", remote_cmd]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=timeout)
    out = (proc.stdout or "") + "\n" + (proc.stderr or "")
    passed = proc.returncode == 0 and "OK (1 test)" in out
    return passed, out


def main() -> int:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Check backend readiness & ADB reverse
    with httpx.Client(base_url=BASE_URL, timeout=10.0) as client:
        health = client.get("/health")
        assert health.status_code == 200, f"Main backend unhealthy: {health.status_code}"
    run_adb("reverse", "tcp:8011", "tcp:8011")
    rev = run_adb("reverse", "--list").stdout.strip()

    # Clear Logcat before test run
    run_adb("logcat", "-c")

    pg_url = ensure_pg_cluster_running()
    engine = create_engine(pg_url)

    tag = f"dw{int(time.time()) % 100000}"
    admin_email = f"admin-{tag}@nutricare.ai"
    admin_pass = "AdminPass!123"
    doc1_name = f"Dr. Priya Sharma {tag}"
    doc1_email = f"doc1-{tag}@clinic.org"
    doc1_pass = "DoctorPass!123"
    doc1_license = f"MED-1-{tag}"

    doc2_name = f"Dr. Karthik Raja {tag}"
    doc2_email = f"doc2-{tag}@clinic.org"
    doc2_pass = "DoctorPass!123"
    doc2_license = f"MED-2-{tag}"

    doc3_name = f"Dr. Network Test {tag}"
    doc3_email = f"doc3-{tag}@clinic.org"
    doc3_pass = "DoctorPass!123"
    doc3_license = f"MED-3-{tag}"

    doc4_name = f"Dr. Restart Revoke {tag}"
    doc4_email = f"doc4-{tag}@clinic.org"
    doc4_pass = "DoctorPass!123"
    doc4_license = f"MED-4-{tag}"

    patient_name = f"Assigned Patient {tag}"
    patient_email = f"pat-a-{tag}@nutricare.ai"
    patient_pass = "PatientPass!123"
    unassigned_email = f"pat-b-{tag}@nutricare.ai"

    results: dict[str, object] = {
        "executed_at_utc": datetime.now(timezone.utc).isoformat(),
        "device_serial": DEVICE_SERIAL,
        "tag": tag,
        "adb_reverse": rev,
        "steps": {},
        "database_checks": {},
        "api_negative_checks": {},
        "safety_checks": {},
        "screenshots": [],
    }

    with engine.begin() as conn:
        admin_uid, _ = seed_synthetic_user(conn, full_name=f"Admin {tag}", email=admin_email, password=admin_pass, role="admin")
        _, doc3_id = seed_synthetic_user(conn, full_name=doc3_name, email=doc3_email, password=doc3_pass, role="doctor", license_no=doc3_license, verification_status="pending")
        doc4_uid, doc4_id = seed_synthetic_user(conn, full_name=doc4_name, email=doc4_email, password=doc4_pass, role="doctor", license_no=doc4_license, verification_status="approved")

    # Seed Patient A (with health/diet surveys, food logs & 3 complete-analysis tickets) + Patient B via real FastAPI endpoints
    with httpx.Client(base_url=BASE_URL, timeout=20.0) as client:
        r_a = client.post("/api/auth/register", json={"full_name": patient_name, "email": patient_email, "password": patient_pass})
        assert r_a.status_code == 200, r_a.text
        pat_a_id = r_a.json()["patient_id"]
        pat_a_headers = {"Authorization": f"Bearer {r_a.json()['access_token']}"}

        r_b = client.post("/api/auth/register", json={"full_name": f"Unassigned Patient {tag}", "email": unassigned_email, "password": patient_pass})
        assert r_b.status_code == 200, r_b.text
        pat_b_id = r_b.json()["patient_id"]

        hs_res = client.post(
            "/api/health-surveys/",
            headers=pat_a_headers,
            json={
                "age": 45,
                "gender": "Male",
                "height_cm": 170.0,
                "weight_kg": 85.0,
                "diagnosed_conditions": ["type2_diabetes", "hypertension"],
                "medications": ["Metformin 500mg"],
                "activity_level": "moderate",
                "smoking_status": "never",
            },
        )
        assert hs_res.status_code == 200, hs_res.text

        ds_res = client.post(
            "/api/diet-surveys/",
            headers=pat_a_headers,
            json={
                "food_preference": "Vegetarian",
                "allergies": ["Peanuts"],
                "dietary_restrictions": ["Low-sugar"],
                "meals_per_day": 3,
                "water_intake_ml": 2200,
            },
        )
        assert ds_res.status_code == 200, ds_res.text

        for meal_slot, food in [("breakfast", "Steamed Idli"), ("lunch", "White Rice"), ("dinner", "Chapati")]:
            fl = client.post(
                "/api/nutrition/food-logs",
                headers=pat_a_headers,
                json={"meal_date": "2026-12-18", "meal_type": meal_slot, "food_name": food, "quantity": 120.0, "quantity_unit": "g"},
            )
            assert fl.status_code == 200, fl.text

        ticket_ids: list[str] = []
        for idx, focus in enumerate(["Breakfast idli glycemic check", "Lunch white rice portion review", "Dinner chapati safety review"], start=1):
            ca = client.post(
                "/api/nutrition/complete-analysis",
                headers=pat_a_headers,
                json={"query": f"Analyze my {focus}", "plan_scope": "daily", "submit_for_doctor_review": True},
            )
            assert ca.status_code == 200, f"complete-analysis #{idx} failed: {ca.text}"
            ticket_ids.append(ca.json()["review_request_id"])

    # Phase 1: Mobile UI Doctor Registration + Pending Block + Admin Reject & Approve
    extras_p1 = {
        "tag": tag,
        "admin_email": admin_email,
        "admin_password": admin_pass,
        "doc1_name": doc1_name,
        "doc1_email": doc1_email,
        "doc1_password": doc1_pass,
        "doc1_license": doc1_license,
        "doc2_name": doc2_name,
        "doc2_email": doc2_email,
        "doc2_password": doc2_pass,
        "doc2_license": doc2_license,
    }
    p1_ok, p1_out = run_instrument_test("test1_doctorRegister_pendingLoginBlock_andAdminApproveRejectUi", extras_p1, timeout=300)
    results["steps"]["phase1_register_pending_admin_ui"] = {"passed": p1_ok, "output": p1_out[-2500:]}
    s1 = capture_screenshot(f"{tag}_after_phase1.png")
    if s1:
        results["screenshots"].append(s1)
    assert p1_ok, f"Phase 1 physical mobile test failed:\n{p1_out}"

    # Verify Phase 1 DB persistence directly in isolated PG
    with engine.connect() as conn:
        d1_row = conn.execute(
            text("SELECT d.id::text, d.verification_status, u.role FROM doctors d JOIN users u ON d.user_id = u.id WHERE u.email = :e"),
            {"e": doc1_email},
        ).fetchone()
        d2_row = conn.execute(
            text("SELECT d.id::text, d.verification_status, u.role FROM doctors d JOIN users u ON d.user_id = u.id WHERE u.email = :e"),
            {"e": doc2_email},
        ).fetchone()
        assert d1_row and d1_row[1] == "approved" and d1_row[2] == "doctor", f"Unexpected Doctor 1 DB state: {d1_row}"
        assert d2_row and d2_row[1] == "rejected" and d2_row[2] == "doctor", f"Unexpected Doctor 2 DB state: {d2_row}"
        doc1_id, doc2_id = d1_row[0], d2_row[0]

    results["database_checks"]["phase1_doctors_persisted"] = {
        "doc1_id": doc1_id,
        "doc1_status": "approved",
        "doc2_id": doc2_id,
        "doc2_status": "rejected",
    }

    # Negative API checks + Admin patient assignment
    with httpx.Client(base_url=BASE_URL, timeout=15.0) as client:
        adm_login = client.post("/api/admin/login", json={"email": admin_email, "password": admin_pass})
        assert adm_login.status_code == 200
        adm_headers = {"Authorization": f"Bearer {adm_login.json()['access_token']}"}

        dup_approve = client.post(f"/api/admin/doctors/{doc1_id}/approve", headers=adm_headers)
        dup_reject = client.post(f"/api/admin/doctors/{doc2_id}/reject", headers=adm_headers)
        rej_approved = client.post(f"/api/admin/doctors/{doc1_id}/reject", headers=adm_headers)
        pat_approve = client.post(f"/api/admin/doctors/{doc1_id}/approve", headers=pat_a_headers)
        pat_reject = client.post(f"/api/admin/doctors/{doc1_id}/reject", headers=pat_a_headers)
        unauth_approve = client.post(f"/api/admin/doctors/{doc1_id}/approve")
        rej_doc_login = client.post("/api/doctors/login", json={"email": doc2_email, "password": doc2_pass})

        assert dup_approve.status_code == 409, dup_approve.text
        assert dup_reject.status_code == 409, dup_reject.text
        assert rej_approved.status_code == 409, rej_approved.text
        assert pat_approve.status_code == 403, pat_approve.text
        assert pat_reject.status_code == 403, pat_reject.text
        assert unauth_approve.status_code == 401, unauth_approve.text
        assert rej_doc_login.status_code == 403 and "rejected" in rej_doc_login.text.lower()

        results["api_negative_checks"] = {
            "duplicate_approve_409": dup_approve.status_code,
            "duplicate_reject_409": dup_reject.status_code,
            "reject_already_approved_409": rej_approved.status_code,
            "patient_unauthorized_approve_403": pat_approve.status_code,
            "patient_unauthorized_reject_403": pat_reject.status_code,
            "unauthenticated_approve_401": unauth_approve.status_code,
            "rejected_doctor_login_403": rej_doc_login.status_code,
        }

        assign_res = client.post(
            "/api/admin/assignments",
            headers=adm_headers,
            json={"doctor_id": doc1_id, "patient_id": pat_a_id},
        )
        assert assign_res.status_code == 200, assign_res.text

    # Phase 2: Rejected error login + Approved login + App restart + Patient profile/surveys + Review Decisions + Patient UI check
    extras_p2 = {
        "tag": tag,
        "doc1_name": doc1_name,
        "doc1_email": doc1_email,
        "doc1_password": doc1_pass,
        "doc2_email": doc2_email,
        "doc2_password": doc2_pass,
        "patient_name": patient_name,
        "patient_email": patient_email,
        "patient_password": patient_pass,
        "unassigned_patient_id": pat_b_id,
    }
    p2_ok, p2_out = run_instrument_test("test2_rejectedAndApprovedDoctorLogin_restart_patientDetails_andReviewDecisionsUi", extras_p2, timeout=360)
    results["steps"]["phase2_doctor_login_review_patient_ui"] = {"passed": p2_ok, "output": p2_out[-2500:]}
    s2 = capture_screenshot(f"{tag}_after_phase2.png")
    if s2:
        results["screenshots"].append(s2)
    assert p2_ok, f"Phase 2 physical mobile test failed:\n{p2_out}"

    # Verify Review Decisions, clinical_use_allowed=false & Notifications directly in PG
    with engine.connect() as conn:
        req_rows = conn.execute(
            text(
                """
                SELECT r.id::text, r.approval_state, r.patient_release_allowed, r.clinical_use_allowed,
                       d.decision, d.clinical_notes
                FROM doctor_review_requests r
                JOIN doctor_review_decisions d ON d.review_request_id = r.id
                WHERE r.patient_id = CAST(:pid AS uuid)
                ORDER BY d.decided_at ASC
                """
            ),
            {"pid": pat_a_id},
        ).fetchall()
        notif_rows = conn.execute(
            text(
                """
                SELECT notification_type, title, lock_screen_safe_summary, is_read
                FROM notifications
                WHERE user_id = CAST(:pid AS uuid)
                ORDER BY created_at DESC
                """
            ),
            {"pid": pat_a_id},
        ).fetchall()

        states = {r[1] for r in req_rows}
        decisions_set = {r[4] for r in req_rows}
        assert len(req_rows) == 3, f"Expected 3 decisions, got {len(req_rows)}"
        assert states == {"APPROVED_FOR_EDUCATIONAL_REVIEW", "MODIFICATION_REQUESTED", "REJECTED_BY_DOCTOR"}, states
        assert decisions_set == {"approve", "request_modification", "reject"}, decisions_set
        assert all(r[3] is False for r in req_rows), "clinical_use_allowed MUST stay False on every ticket"
        clinician_notifs = [n for n in notif_rows if "Clinician Review Update" in n[1]]
        assert len(clinician_notifs) == 3, f"Expected 3 clinician notifications, got {len(clinician_notifs)}"
        assert all("diabetes" not in n[2].lower() for n in clinician_notifs)

    results["database_checks"]["phase2_reviews_and_notifications"] = {
        "review_states": sorted(states),
        "decisions_recorded": sorted(decisions_set),
        "all_clinical_use_allowed_false": True,
        "patient_clinician_notifications_count": len(clinician_notifs),
    }
    results["safety_checks"]["clinical_use_allowed"] = False
    results["safety_checks"]["lock_screen_omits_medical_condition"] = True

    # Phase 3: Network failure during approval -> UI Retry/Error -> Recovery
    stop_sync = threading.Event()

    def sync_network_toggle():
        proc = subprocess.Popen(
            [str(ADB_EXE), "-s", DEVICE_SERIAL, "logcat", "-s", "NUTRICARE_SYNC"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        cut_done = False
        restore_done = False
        try:
            assert proc.stdout is not None
            while not stop_sync.is_set():
                line = proc.stdout.readline()
                if not line:
                    break
                if (not cut_done) and "OPENED_DOCTOR_DETAILS_READY_TO_CUT_NETWORK" in line:
                    run_adb("reverse", "--remove", "tcp:8011", check=False)
                    cut_done = True
                elif cut_done and (not restore_done) and "NETWORK_ERROR_VERIFIED_RESTORE_NOW" in line:
                    run_adb("reverse", "tcp:8011", "tcp:8011", check=False)
                    restore_done = True
                    break
        finally:
            proc.terminate()

    run_adb("logcat", "-c")
    t_net = threading.Thread(target=sync_network_toggle, daemon=True)
    t_net.start()
    try:
        p3_ok, p3_out = run_instrument_test(
            "test3_adminNetworkFailureDuringApproval_showsErrorAndRetryRecovery",
            {"tag": tag, "admin_email": admin_email, "admin_password": admin_pass, "doc3_name": doc3_name},
            timeout=240,
        )
    finally:
        stop_sync.set()
        run_adb("reverse", "tcp:8011", "tcp:8011", check=False)
        t_net.join(timeout=5)

    results["steps"]["phase3_network_failure_recovery"] = {"passed": p3_ok, "output": p3_out[-2500:]}
    assert p3_ok, f"Phase 3 physical mobile test failed:\n{p3_out}"

    with engine.connect() as conn:
        d3_status = conn.execute(text("SELECT verification_status FROM doctors WHERE id = CAST(:id AS uuid)"), {"id": doc3_id}).scalar()
        assert d3_status == "approved", f"Expected Doctor 3 approved after retry, got {d3_status}"

    # Phase 4: Revoked Doctor 4 session on restart -> redirected cleanly out of Dashboard
    stop_rev = threading.Event()

    def sync_revoke_doc4():
        proc = subprocess.Popen(
            [str(ADB_EXE), "-s", DEVICE_SERIAL, "logcat", "-s", "NUTRICARE_SYNC"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        try:
            assert proc.stdout is not None
            while not stop_rev.is_set():
                line = proc.stdout.readline()
                if not line:
                    break
                if "DOCTOR4_LOGGED_IN_READY_TO_REVOKE" in line:
                    with engine.begin() as conn:
                        conn.execute(text("UPDATE doctors SET verification_status='rejected' WHERE id = CAST(:id AS uuid)"), {"id": doc4_id})
                        conn.execute(text("UPDATE patient_sessions SET revoked_at=NOW() WHERE patient_id = CAST(:uid AS uuid) AND revoked_at IS NULL"), {"uid": doc4_uid})
                    break
        finally:
            proc.terminate()

    run_adb("logcat", "-c")
    t_rev = threading.Thread(target=sync_revoke_doc4, daemon=True)
    t_rev.start()
    try:
        p4_ok, p4_out = run_instrument_test(
            "test4_revokedOrRejectedDoctorSessionOnRestart_redirectsOutOfDashboard",
            {"tag": tag, "doc4_email": doc4_email, "doc4_password": doc4_pass},
            timeout=180,
        )
    finally:
        stop_rev.set()
        t_rev.join(timeout=5)

    results["steps"]["phase4_revoked_doctor_restart_guard"] = {"passed": p4_ok, "output": p4_out[-2500:]}
    assert p4_ok, f"Phase 4 physical mobile test failed:\n{p4_out}"

    # Capture targeted Logcat & Backend stdout excerpt
    lc = run_adb("logcat", "-d", "-s", "NUTRICARE_DOC_E2E", "NUTRICARE_SYNC", check=False).stdout
    results["logcat_highlights"] = lc.splitlines()[-60:]
    main_log = Path(os.environ.get("TEMP", "")) / "nutricare_local_logs" / "main_stdout.log"
    if main_log.exists():
        results["backend_log_tail"] = main_log.read_text(encoding="utf-8", errors="ignore").splitlines()[-50:]

    out_file = REPORT_DIR / "doctor_workflow_physical_verification.json"
    out_file.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"DOCTOR_WORKFLOW_PHYSICAL_VERIFICATION_PASSED: tag={tag} artifact={out_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
