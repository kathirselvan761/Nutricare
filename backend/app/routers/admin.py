from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import (
    get_current_session,
    require_admin,
    verify_password,
)
from app.models import DietSurvey, Doctor, DoctorPatientAssignment, HealthSurvey, PatientSession, User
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


@router.get("/overview", response_model=AdminOverviewResponse)
def get_admin_overview(
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Return a read-only summary of patients and surveys for authenticated admins."""
    total_patients = db.query(User).filter(User.role == "patient").count()
    total_health_surveys = db.query(HealthSurvey).count()
    total_diet_surveys = db.query(DietSurvey).count()

    return AdminOverviewResponse(
        admin_id=current_admin.id,
        email=current_admin.email,
        role=current_admin.role,
        total_patients=total_patients,
        total_health_surveys=total_health_surveys,
        total_diet_surveys=total_diet_surveys,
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
    """List all admin-approved doctors."""
    rows = (
        db.query(Doctor, User)
        .join(User, Doctor.user_id == User.id)
        .filter(Doctor.verification_status == "approved")
        .order_by(Doctor.created_at.desc())
        .all()
    )
    return [build_doctor_summary(doctor, user) for doctor, user in rows]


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
    return build_doctor_summary(doctor, user)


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
    if existing is None:
        assignment = DoctorPatientAssignment(
            doctor_id=doctor.id,
            patient_id=patient.id,
            status="active",
        )
        db.add(assignment)
        db.flush()
    else:
        existing.status = "active"
        assignment = existing

    db.commit()
    db.refresh(assignment)
    return {
        "assignment_id": str(assignment.id),
        "doctor_id": str(assignment.doctor_id),
        "patient_id": str(assignment.patient_id),
        "status": assignment.status,
    }
