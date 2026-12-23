from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import (
    get_current_session,
    require_admin,
    verify_password,
)
from app.models import (
    DietSurvey,
    Doctor,
    DoctorPatientAssignment,
    HealthSurvey,
    Notification,
    PatientSession,
    User,
)
from app.routers.auth import _issue_session_for_user
from app.routers.doctor import build_doctor_summary
from app.schemas import (
    AdminAuthResponse,
    AdminLoginRequest,
    AdminOverviewResponse,
    AdminProfileResponse,
    DoctorApprovalResponse,
    DoctorPatientAssignmentCreate,
    DoctorSummaryResponse,
    SessionRevokeResponse,
)
from app.schemas.admin import (
    AdminPatientListItem,
    AdminPatientListResponse,
    AssignmentDetailItem,
    AssignmentListResponse,
    AssignmentReassignRequest,
    DoctorAssignedPatientsResponse,
)

router = APIRouter(
    prefix="/api/admin",
    tags=["Admin"],
)


@router.post("/login", response_model=AdminAuthResponse)
def login_admin(
    payload: AdminLoginRequest,
    db: Session = Depends(get_db),
):
    """Authenticate an existing admin user by email and password."""
    user = (
        db.query(User)
        .filter(func.lower(User.email) == payload.email)
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is inactive",
        )

    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )

    raw_token = _issue_session_for_user(user, db)
    db.commit()
    db.refresh(user)

    return AdminAuthResponse(
        admin_id=user.id,
        access_token=raw_token,
        token_type="bearer",
        profile=AdminProfileResponse.from_orm(user),
    )


@router.get("/me", response_model=AdminProfileResponse)
def get_admin_profile(
    current_admin: User = Depends(require_admin),
):
    """Return the authenticated admin's profile."""
    return AdminProfileResponse.from_orm(current_admin)


def _safe_create_notification(
    db: Session,
    *,
    user_id: UUID,
    notification_type: str,
    title: str,
    message: str,
    dedup_key: str,
) -> None:
    """Create a privacy-safe notification only if dedup_key does not already exist.

    Uses a savepoint so a schema mismatch on older databases never aborts the
    parent doctor-patient assignment transaction.
    """
    try:
        with db.begin_nested():
            exists = (
                db.query(Notification.id)
                .filter(Notification.user_id == user_id, Notification.dedup_key == dedup_key)
                .first()
            )
            if exists is not None:
                return
            db.add(
                Notification(
                    user_id=user_id,
                    notification_type=notification_type,
                    title=title,
                    message=message,
                    lock_screen_safe_summary=message[:160],
                    dedup_key=dedup_key[:128],
                )
            )
            db.flush()
    except Exception:
        # Assignment itself remains committed even if notifications schema is behind.
        return


def _active_counts_by_doctor(db: Session, doctor_ids: list[UUID]) -> dict[UUID, int]:
    if not doctor_ids:
        return {}
    rows = (
        db.query(DoctorPatientAssignment.doctor_id, func.count(DoctorPatientAssignment.id))
        .filter(
            DoctorPatientAssignment.doctor_id.in_(doctor_ids),
            DoctorPatientAssignment.status == "active",
        )
        .group_by(DoctorPatientAssignment.doctor_id)
        .all()
    )
    return {doc_id: int(cnt) for doc_id, cnt in rows}


@router.get("/overview", response_model=AdminOverviewResponse)
def get_admin_overview(
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Return a read-only summary of patients, surveys, doctors, and assignments for admins."""
    total_patients = db.query(User).filter(User.role == "patient").count()
    total_active_patients = (
        db.query(User).filter(User.role == "patient", User.is_active.is_(True)).count()
    )
    total_health_surveys = db.query(HealthSurvey).count()
    total_diet_surveys = db.query(DietSurvey).count()
    total_approved_doctors = (
        db.query(Doctor).filter(Doctor.verification_status == "approved").count()
    )
    active_assignments = (
        db.query(DoctorPatientAssignment)
        .filter(DoctorPatientAssignment.status == "active")
        .count()
    )
    assigned_patients = (
        db.query(func.count(func.distinct(DoctorPatientAssignment.patient_id)))
        .join(User, User.id == DoctorPatientAssignment.patient_id)
        .filter(
            DoctorPatientAssignment.status == "active",
            User.role == "patient",
            User.is_active.is_(True),
        )
        .scalar()
        or 0
    )
    unassigned_patients = max(total_active_patients - int(assigned_patients), 0)

    return AdminOverviewResponse(
        admin_id=current_admin.id,
        email=current_admin.email,
        role=current_admin.role,
        total_patients=total_patients,
        total_health_surveys=total_health_surveys,
        total_diet_surveys=total_diet_surveys,
        total_active_patients=total_active_patients,
        total_approved_doctors=total_approved_doctors,
        assigned_patients=int(assigned_patients),
        unassigned_patients=unassigned_patients,
        active_assignments=active_assignments,
    )


@router.post("/logout", response_model=SessionRevokeResponse)
def logout_admin(
    current_admin: User = Depends(require_admin),
    session: PatientSession = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    """Revoke the current admin session."""
    session.revoked_at = datetime.now(timezone.utc)
    db.commit()
    return SessionRevokeResponse(message="Admin session revoked successfully")


@router.get("/doctors/pending", response_model=list[DoctorSummaryResponse])
def list_pending_doctors(
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """List all doctors awaiting admin approval."""
    rows = (
        db.query(Doctor, User)
        .join(User, Doctor.user_id == User.id)
        .filter(Doctor.verification_status == "pending")
        .order_by(Doctor.created_at.asc())
        .all()
    )
    return [build_doctor_summary(doctor, user) for doctor, user in rows]


@router.get("/doctors/approved", response_model=list[DoctorSummaryResponse])
def list_approved_doctors(
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """List all admin-approved doctors with active assigned patient counts."""
    rows = (
        db.query(Doctor, User)
        .join(User, Doctor.user_id == User.id)
        .filter(Doctor.verification_status == "approved")
        .order_by(Doctor.created_at.desc())
        .all()
    )
    counts = _active_counts_by_doctor(db, [doctor.id for doctor, _ in rows])
    summaries = []
    for doctor, user in rows:
        summary = build_doctor_summary(doctor, user)
        summary.active_patient_count = counts.get(doctor.id, 0)
        summaries.append(summary)
    return summaries


@router.get("/doctors/{doctor_id}", response_model=DoctorSummaryResponse)
def get_doctor_details(
    doctor_id: UUID,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Retrieve details for a specific doctor registration."""
    row = (
        db.query(Doctor, User)
        .join(User, Doctor.user_id == User.id)
        .filter(Doctor.id == doctor_id)
        .first()
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor not found",
        )
    doctor, user = row
    summary = build_doctor_summary(doctor, user)
    counts = _active_counts_by_doctor(db, [doctor.id])
    summary.active_patient_count = counts.get(doctor.id, 0)
    return summary


@router.post("/doctors/{doctor_id}/approve", response_model=DoctorApprovalResponse)
def approve_doctor(
    doctor_id: UUID,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Approve a pending doctor registration."""
    row = (
        db.query(Doctor, User)
        .join(User, Doctor.user_id == User.id)
        .filter(Doctor.id == doctor_id)
        .first()
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor not found",
        )

    doctor, user = row
    current_status = (doctor.verification_status or "pending").lower()
    if current_status == "approved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Doctor registration is already approved",
        )
    if current_status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Doctor registration is already {current_status}",
        )

    doctor.verification_status = "approved"
    db.commit()
    db.refresh(doctor)

    return DoctorApprovalResponse(
        message="Doctor approved successfully",
        doctor=build_doctor_summary(doctor, user),
    )


@router.post("/doctors/{doctor_id}/reject", response_model=DoctorApprovalResponse)
def reject_doctor(
    doctor_id: UUID,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Reject a pending doctor registration and revoke active sessions."""
    from datetime import datetime, timezone
    from app.models import PatientSession

    row = (
        db.query(Doctor, User)
        .join(User, Doctor.user_id == User.id)
        .filter(Doctor.id == doctor_id)
        .first()
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor not found",
        )

    doctor, user = row
    current_status = (doctor.verification_status or "pending").lower()
    if current_status == "rejected":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Doctor registration is already rejected",
        )
    if current_status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Doctor registration is already {current_status}",
        )

    doctor.verification_status = "rejected"
    db.query(PatientSession).filter(
        PatientSession.patient_id == user.id,
        PatientSession.revoked_at.is_(None),
    ).update({"revoked_at": datetime.now(timezone.utc)})
    db.commit()
    db.refresh(doctor)

    return DoctorApprovalResponse(
        message="Doctor registration rejected",
        doctor=build_doctor_summary(doctor, user),
    )


@router.post("/assignments")
def assign_patient_to_doctor(
    payload: DoctorPatientAssignmentCreate,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Assign an active patient to an admin-approved doctor."""
    doctor = db.query(Doctor).filter(Doctor.id == payload.doctor_id).first()
    if doctor is None:
        raise HTTPException(status_code=404, detail="Doctor not found")
    if doctor.verification_status != "approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only approved doctors can receive patient assignments",
        )
    patient = db.query(User).filter(User.id == payload.patient_id).first()
    if patient is None or patient.role != "patient" or not patient.is_active:
        raise HTTPException(status_code=404, detail="Active patient account not found")
    if doctor.user_id == patient.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Self-assignment between same user account is prohibited",
        )

    existing = (
        db.query(DoctorPatientAssignment)
        .filter(
            DoctorPatientAssignment.doctor_id == doctor.id,
            DoctorPatientAssignment.patient_id == patient.id,
        )
        .first()
    )
    should_notify = False
    if existing is None:
        assignment = DoctorPatientAssignment(
            doctor_id=doctor.id,
            patient_id=patient.id,
            status="active",
        )
        db.add(assignment)
        db.flush()
        should_notify = True
    else:
        if existing.status != "active":
            existing.status = "active"
            existing.assigned_at = datetime.now(timezone.utc)
            should_notify = True
        assignment = existing

    if should_notify:
        ts_key = str(assignment.assigned_at or datetime.now(timezone.utc).isoformat())[:19]
        _safe_create_notification(
            db,
            user_id=patient.id,
            notification_type="DOCTOR_ASSIGNMENT",
            title="Care Team Update",
            message="A doctor has been assigned to your care.",
            dedup_key=f"assign-pat-{assignment.id}-{ts_key}",
        )
        _safe_create_notification(
            db,
            user_id=doctor.user_id,
            notification_type="DOCTOR_ASSIGNMENT",
            title="New Patient Assignment",
            message="A new patient has been assigned to you.",
            dedup_key=f"assign-doc-{assignment.id}-{ts_key}",
        )

    db.commit()
    db.refresh(assignment)
    return {
        "assignment_id": str(assignment.id),
        "doctor_id": str(assignment.doctor_id),
        "patient_id": str(assignment.patient_id),
        "status": assignment.status,
    }


@router.get("/patients", response_model=AdminPatientListResponse)
def list_admin_patients(
    search: Optional[str] = Query(default=None, max_length=120),
    assignment_filter: str = Query(default="all", alias="filter", pattern="^(all|assigned|unassigned)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """List active patients with minimum administrative fields (no medical history)."""
    assigned_subq = (
        db.query(DoctorPatientAssignment.patient_id)
        .filter(DoctorPatientAssignment.status == "active")
        .distinct()
        .subquery()
    )
    query = db.query(User).filter(User.role == "patient", User.is_active.is_(True))

    if search and search.strip():
        q_lower = search.strip().lower()
        all_candidates = (
            db.query(User)
            .filter(User.role == "patient", User.is_active.is_(True))
            .order_by(User.created_at.desc())
            .all()
        )
        matched_ids = [
            u.id
            for u in all_candidates
            if q_lower in (u.full_name or "").lower()
            or q_lower in (u.email or "").lower()
            or q_lower in str(u.id).lower()
        ]
        query = db.query(User).filter(User.id.in_(matched_ids)) if matched_ids else db.query(User).filter(User.id.is_(None))

    if assignment_filter == "assigned":
        query = query.filter(User.id.in_(db.query(assigned_subq.c.patient_id)))
    elif assignment_filter == "unassigned":
        query = query.filter(~User.id.in_(db.query(assigned_subq.c.patient_id)))

    total = query.count()
    patients = (
        query.order_by(User.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    patient_ids = [p.id for p in patients]
    doc_map: dict[UUID, list[str]] = {pid: [] for pid in patient_ids}
    if patient_ids:
        a_rows = (
            db.query(DoctorPatientAssignment.patient_id, User.full_name)
            .join(Doctor, Doctor.id == DoctorPatientAssignment.doctor_id)
            .join(User, User.id == Doctor.user_id)
            .filter(
                DoctorPatientAssignment.patient_id.in_(patient_ids),
                DoctorPatientAssignment.status == "active",
            )
            .all()
        )
        for pid, dname in a_rows:
            doc_map.setdefault(pid, []).append(dname or "Doctor")

    items = [
        AdminPatientListItem(
            patient_id=p.id,
            full_name=p.full_name,
            email=p.email,
            is_active=bool(p.is_active),
            assignment_status="assigned" if doc_map.get(p.id) else "unassigned",
            assigned_doctor_names=doc_map.get(p.id, []),
            active_assignment_count=len(doc_map.get(p.id, [])),
        )
        for p in patients
    ]
    return AdminPatientListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/assignments", response_model=AssignmentListResponse)
def list_admin_assignments(
    status_filter: str = Query(default="all", alias="status", pattern="^(all|active|inactive)$"),
    doctor_id: Optional[UUID] = Query(default=None),
    patient_id: Optional[UUID] = Query(default=None),
    search: Optional[str] = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """List doctor-patient assignments with audit timestamps and filtering."""
    doc_user = User.__table__.alias("doc_user")
    pat_user = User.__table__.alias("pat_user")

    query = (
        db.query(
            DoctorPatientAssignment,
            Doctor.specialization,
            Doctor.verification_status,
            doc_user.c.full_name.label("doctor_name"),
            pat_user.c.full_name.label("patient_name"),
            pat_user.c.email.label("patient_email"),
        )
        .join(Doctor, Doctor.id == DoctorPatientAssignment.doctor_id)
        .join(doc_user, doc_user.c.id == Doctor.user_id)
        .join(pat_user, pat_user.c.id == DoctorPatientAssignment.patient_id)
    )

    if status_filter != "all":
        query = query.filter(DoctorPatientAssignment.status == status_filter)
    if doctor_id is not None:
        query = query.filter(DoctorPatientAssignment.doctor_id == doctor_id)
    if patient_id is not None:
        query = query.filter(DoctorPatientAssignment.patient_id == patient_id)

    rows = query.order_by(DoctorPatientAssignment.assigned_at.desc()).all()
    if search and search.strip():
        q = search.strip().lower()
        rows = [
            r
            for r in rows
            if q in (r.doctor_name or "").lower()
            or q in (r.patient_name or "").lower()
            or q in (r.patient_email or "").lower()
            or q in str(r[0].id).lower()
        ]

    total = len(rows)
    start = (page - 1) * page_size
    page_rows = rows[start : start + page_size]

    items = [
        AssignmentDetailItem(
            assignment_id=r[0].id,
            doctor_id=r[0].doctor_id,
            doctor_name=r.doctor_name,
            doctor_specialization=r.specialization,
            doctor_verification_status=r.verification_status,
            patient_id=r[0].patient_id,
            patient_name=r.patient_name,
            patient_email=r.patient_email,
            assigned_at=r[0].assigned_at,
            status=r[0].status,
        )
        for r in page_rows
    ]
    return AssignmentListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/doctors/{doctor_id}/patients", response_model=DoctorAssignedPatientsResponse)
def list_doctor_assigned_patients(
    doctor_id: UUID,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """List active assigned patients for a specific doctor."""
    doctor = db.query(Doctor).filter(Doctor.id == doctor_id).first()
    if doctor is None:
        raise HTTPException(status_code=404, detail="Doctor not found")

    rows = (
        db.query(User)
        .join(DoctorPatientAssignment, DoctorPatientAssignment.patient_id == User.id)
        .filter(
            DoctorPatientAssignment.doctor_id == doctor.id,
            DoctorPatientAssignment.status == "active",
            User.role == "patient",
        )
        .order_by(DoctorPatientAssignment.assigned_at.desc())
        .all()
    )
    items = [
        AdminPatientListItem(
            patient_id=u.id,
            full_name=u.full_name,
            email=u.email,
            is_active=bool(u.is_active),
            assignment_status="assigned",
            assigned_doctor_names=[],
            active_assignment_count=1,
        )
        for u in rows
    ]
    return DoctorAssignedPatientsResponse(
        doctor_id=doctor.id,
        active_patient_count=len(items),
        patients=items,
    )


@router.patch("/assignments/{assignment_id}/reassign")
def reassign_patient(
    assignment_id: UUID,
    payload: AssignmentReassignRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Atomically deactivate an existing assignment and assign the patient to another approved doctor."""
    old_assignment = (
        db.query(DoctorPatientAssignment)
        .filter(DoctorPatientAssignment.id == assignment_id)
        .first()
    )
    if old_assignment is None:
        raise HTTPException(status_code=404, detail="Assignment not found")
    if old_assignment.doctor_id == payload.new_doctor_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New doctor must be different from the current doctor",
        )

    new_doctor = db.query(Doctor).filter(Doctor.id == payload.new_doctor_id).first()
    if new_doctor is None:
        raise HTTPException(status_code=404, detail="Target doctor not found")
    if new_doctor.verification_status != "approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only approved doctors can receive patient assignments",
        )
    if new_doctor.user_id == old_assignment.patient_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Self-assignment between same user account is prohibited",
        )

    old_doctor = db.query(Doctor).filter(Doctor.id == old_assignment.doctor_id).first()
    old_assignment.status = "inactive"

    existing_target = (
        db.query(DoctorPatientAssignment)
        .filter(
            DoctorPatientAssignment.doctor_id == new_doctor.id,
            DoctorPatientAssignment.patient_id == old_assignment.patient_id,
        )
        .first()
    )
    now_utc = datetime.now(timezone.utc)
    if existing_target is None:
        new_assignment = DoctorPatientAssignment(
            doctor_id=new_doctor.id,
            patient_id=old_assignment.patient_id,
            status="active",
            assigned_at=now_utc,
        )
        db.add(new_assignment)
        db.flush()
    else:
        existing_target.status = "active"
        existing_target.assigned_at = now_utc
        new_assignment = existing_target

    ts_key = str(now_utc.isoformat())[:19]
    _safe_create_notification(
        db,
        user_id=old_assignment.patient_id,
        notification_type="DOCTOR_ASSIGNMENT",
        title="Care Team Update",
        message="Your care team assignment has been updated.",
        dedup_key=f"reassign-pat-{new_assignment.id}-{ts_key}",
    )
    _safe_create_notification(
        db,
        user_id=new_doctor.user_id,
        notification_type="DOCTOR_ASSIGNMENT",
        title="New Patient Assignment",
        message="A new patient has been assigned to you.",
        dedup_key=f"reassign-newdoc-{new_assignment.id}-{ts_key}",
    )
    if old_doctor is not None:
        _safe_create_notification(
            db,
            user_id=old_doctor.user_id,
            notification_type="DOCTOR_ASSIGNMENT",
            title="Patient Assignment Updated",
            message="A patient assignment has been reassigned.",
            dedup_key=f"reassign-olddoc-{old_assignment.id}-{ts_key}",
        )

    db.commit()
    db.refresh(new_assignment)
    return {
        "previous_assignment_id": str(old_assignment.id),
        "previous_status": old_assignment.status,
        "assignment_id": str(new_assignment.id),
        "doctor_id": str(new_assignment.doctor_id),
        "patient_id": str(new_assignment.patient_id),
        "status": new_assignment.status,
    }


@router.patch("/assignments/{assignment_id}/unassign")
def unassign_patient(
    assignment_id: UUID,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Deactivate an assignment while preserving assignment history."""
    assignment = (
        db.query(DoctorPatientAssignment)
        .filter(DoctorPatientAssignment.id == assignment_id)
        .first()
    )
    if assignment is None:
        raise HTTPException(status_code=404, detail="Assignment not found")

    was_active = assignment.status == "active"
    assignment.status = "inactive"
    if was_active:
        doctor = db.query(Doctor).filter(Doctor.id == assignment.doctor_id).first()
        ts_key = str(datetime.now(timezone.utc).isoformat())[:19]
        _safe_create_notification(
            db,
            user_id=assignment.patient_id,
            notification_type="DOCTOR_ASSIGNMENT",
            title="Care Team Update",
            message="A doctor assignment has been removed from your care team.",
            dedup_key=f"unassign-pat-{assignment.id}-{ts_key}",
        )
        if doctor is not None:
            _safe_create_notification(
                db,
                user_id=doctor.user_id,
                notification_type="DOCTOR_ASSIGNMENT",
                title="Patient Assignment Removed",
                message="A patient assignment has been deactivated.",
                dedup_key=f"unassign-doc-{assignment.id}-{ts_key}",
            )

    db.commit()
    db.refresh(assignment)
    return {
        "assignment_id": str(assignment.id),
        "doctor_id": str(assignment.doctor_id),
        "patient_id": str(assignment.patient_id),
        "status": assignment.status,
    }
