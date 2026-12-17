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
from app.models import (
    DietSurvey,
    Doctor,
    DoctorDietaryRecommendation,
    DoctorPatientAssignment,
    HealthSurvey,
    NutritionalAnalysisHistory,
    NutritionalFood,
    PatientSession,
    User,
)
from app.routers.auth import _issue_session_for_user
from app.routers.doctor import build_doctor_summary
from app.schemas import (
    AdminAssignDoctorRequest,
    AdminAssignDoctorResponse,
    AdminAuthResponse,
    AdminEngineStatusResponse,
    AdminLoginRequest,
    AdminOverviewResponse,
    AdminPatientDetailResponse,
    AdminPatientSummaryResponse,
    AdminProfileResponse,
    AdminRecommendationActivityItem,
    AdminRecommendationActivityResponse,
    AdminRejectDoctorRequest,
    DoctorApprovalResponse,
    DoctorSummaryResponse,
    SessionRevokeResponse,
)
from app.services.ai_service import fetch_ai_combined_status
from app.services.nutritional_engine import ENGINE_VERSION, ensure_verified_foods_seeded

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
    doctor.verification_status = "approved"
    doctor.rejection_reason = None
    db.commit()
    db.refresh(doctor)

    return DoctorApprovalResponse(
        message="Doctor approved successfully",
        doctor=build_doctor_summary(doctor, user),
    )


@router.get("/doctors", response_model=list[DoctorSummaryResponse])
def list_all_doctors(
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """List all registered doctors across pending, approved, and rejected statuses."""
    rows = (
        db.query(Doctor, User)
        .join(User, Doctor.user_id == User.id)
        .order_by(Doctor.created_at.desc())
        .all()
    )
    return [build_doctor_summary(doctor, user) for doctor, user in rows]


@router.post("/doctors/{doctor_id}/reject", response_model=DoctorApprovalResponse)
def reject_doctor(
    doctor_id: UUID,
    payload: AdminRejectDoctorRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Reject a doctor registration with a recorded reason."""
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
    doctor.verification_status = "rejected"
    doctor.rejection_reason = payload.reason
    db.commit()
    db.refresh(doctor)

    return DoctorApprovalResponse(
        message="Doctor registration rejected",
        doctor=build_doctor_summary(doctor, user),
    )


def _build_admin_patient_detail(patient: User, db: Session) -> AdminPatientDetailResponse:
    active_assignment = (
        db.query(DoctorPatientAssignment, Doctor, User)
        .join(Doctor, DoctorPatientAssignment.doctor_id == Doctor.id)
        .join(User, Doctor.user_id == User.id)
        .filter(
            DoctorPatientAssignment.patient_id == patient.id,
            DoctorPatientAssignment.status == "active",
        )
        .order_by(DoctorPatientAssignment.assigned_at.desc())
        .first()
    )
    has_health = (
        db.query(HealthSurvey.id).filter(HealthSurvey.patient_id == patient.id).first() is not None
    )
    has_diet = (
        db.query(DietSurvey.id).filter(DietSurvey.patient_id == patient.id).first() is not None
    )

    assignment = active_assignment[0] if active_assignment else None
    doctor = active_assignment[1] if active_assignment else None
    doctor_user = active_assignment[2] if active_assignment else None

    return AdminPatientDetailResponse(
        patient_id=patient.id,
        full_name=patient.full_name,
        email=patient.email,
        phone_number=patient.phone_number,
        is_active=bool(patient.is_active),
        created_at=patient.created_at,
        assigned_doctor_id=doctor.id if doctor else None,
        assigned_doctor_name=doctor_user.full_name if doctor_user else None,
        assigned_doctor_email=doctor_user.email if doctor_user else None,
        assignment_status=assignment.status if assignment else None,
        health_survey_completed=has_health,
        diet_survey_completed=has_diet,
        assigned_at=assignment.assigned_at if assignment else None,
    )


@router.get("/patients", response_model=list[AdminPatientSummaryResponse])
def list_registered_patients(
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """List registered patients along with their active doctor assignment (if any)."""
    patients = (
        db.query(User)
        .filter(User.role == "patient", User.email.isnot(None))
        .order_by(User.created_at.desc())
        .all()
    )
    return [_build_admin_patient_detail(patient, db) for patient in patients]


@router.get("/patients/{patient_id}", response_model=AdminPatientDetailResponse)
def get_registered_patient_details(
    patient_id: UUID,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Retrieve a registered patient's details and current doctor assignment."""
    patient = (
        db.query(User)
        .filter(User.id == patient_id, User.role == "patient")
        .first()
    )
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found",
        )
    return _build_admin_patient_detail(patient, db)


@router.post("/patients/{patient_id}/assign-doctor", response_model=AdminAssignDoctorResponse)
def assign_doctor_to_patient(
    patient_id: UUID,
    payload: AdminAssignDoctorRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Assign or reassign a patient to an admin-approved doctor."""
    patient = (
        db.query(User)
        .filter(User.id == patient_id, User.role == "patient")
        .first()
    )
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found",
        )

    doctor = db.query(Doctor).filter(Doctor.id == payload.doctor_id).first()
    if not doctor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor not found",
        )
    if doctor.verification_status != "approved":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Only approved doctors can be assigned to patients",
        )

    now = datetime.now(timezone.utc)
    existing_for_patient = (
        db.query(DoctorPatientAssignment)
        .filter(DoctorPatientAssignment.patient_id == patient.id)
        .all()
    )
    target_assignment = None
    for row in existing_for_patient:
        if row.doctor_id == doctor.id:
            target_assignment = row
        elif row.status == "active":
            row.status = "inactive"

    if target_assignment is not None:
        target_assignment.status = "active"
        target_assignment.assigned_at = now
    else:
        db.add(
            DoctorPatientAssignment(
                doctor_id=doctor.id,
                patient_id=patient.id,
                status="active",
                assigned_at=now,
            )
        )

    db.commit()
    return AdminAssignDoctorResponse(
        message="Doctor assigned to patient successfully",
        patient=_build_admin_patient_detail(patient, db),
    )


@router.get("/recommendations/activity", response_model=AdminRecommendationActivityResponse)
def get_recommendation_activity(
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Monitor doctor-authored recommendation and nutritional analysis activity (read-only)."""
    total_recs = db.query(DoctorDietaryRecommendation).count()
    draft_count = (
        db.query(DoctorDietaryRecommendation)
        .filter(DoctorDietaryRecommendation.status == "DRAFT")
        .count()
    )
    submitted_count = (
        db.query(DoctorDietaryRecommendation)
        .filter(DoctorDietaryRecommendation.status.in_(("SUBMITTED", "UPDATED")))
        .count()
    )
    total_analyses = db.query(NutritionalAnalysisHistory).count()
    recent = (
        db.query(DoctorDietaryRecommendation)
        .order_by(DoctorDietaryRecommendation.created_at.desc())
        .limit(20)
        .all()
    )
    return AdminRecommendationActivityResponse(
        total_recommendations=total_recs,
        draft_count=draft_count,
        submitted_count=submitted_count,
        total_nutritional_analyses=total_analyses,
        recent_items=[
            AdminRecommendationActivityItem(
                recommendation_id=r.id,
                patient_id=r.patient_id,
                doctor_id=r.doctor_id,
                title=r.title,
                status=r.status,
                created_at=r.created_at,
                submitted_at=r.submitted_at,
            )
            for r in recent
        ],
    )


@router.get("/engine-status", response_model=AdminEngineStatusResponse)
async def get_admin_engine_status(
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Return both external AI ML server status and independent Nutritional Engine status."""
    ensure_verified_foods_seeded(db)
    food_count = (
        db.query(NutritionalFood)
        .filter(NutritionalFood.verification_status == "verified")
        .count()
    )
    ml_status = await fetch_ai_combined_status()
    return AdminEngineStatusResponse(
        ml_research_server=ml_status,
        nutritional_engine={
            "status": "available",
            "engine_version": ENGINE_VERSION,
            "verified_food_count": food_count,
            "independent_of_ml_models": True,
        },
    )
