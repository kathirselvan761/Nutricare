from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import (
    generate_access_token,
    get_current_patient,
    get_current_session,
    hash_token,
)
from app.models import DietSurvey, Doctor, DoctorPatientAssignment, HealthSurvey, PatientSession, User
from app.schemas import (
    AnonymousPatientResponse,
    PatientProfileResponse,
    PatientProfileUpdate,
    SessionRevokeResponse,
)

SESSION_TTL_DAYS = 90

router = APIRouter(
    prefix="/api/patients",
    tags=["Patient Sessions"],
)


def _build_profile_response(patient: User, db: Session) -> PatientProfileResponse:
    has_health_survey = (
        db.query(HealthSurvey.id)
        .filter(HealthSurvey.patient_id == patient.id)
        .first()
        is not None
    )
    has_diet_survey = (
        db.query(DietSurvey.id)
        .filter(DietSurvey.patient_id == patient.id)
        .first()
        is not None
    )
    return PatientProfileResponse(
        id=patient.id,
        full_name=patient.full_name,
        email=patient.email,
        phone_number=patient.phone_number,
        role=patient.role,
        is_active=bool(patient.is_active),
        created_at=patient.created_at,
        health_survey_completed=has_health_survey,
        diet_survey_completed=has_diet_survey,
    )


@router.post("/anonymous", response_model=AnonymousPatientResponse)
def create_anonymous_patient(db: Session = Depends(get_db)):
    """Create an anonymous patient record and issue a bearer session token."""
    patient = User(
        role="patient",
        is_active=True,
    )
    raw_token = generate_access_token()
    token_digest = hash_token(raw_token)
    expires_at = datetime.now(timezone.utc) + timedelta(days=SESSION_TTL_DAYS)

    try:
        db.add(patient)
        db.flush()

        session = PatientSession(
            patient_id=patient.id,
            token_hash=token_digest,
            expires_at=expires_at,
        )
        db.add(session)
        db.commit()
        db.refresh(patient)

        return AnonymousPatientResponse(
            patient_id=patient.id,
            access_token=raw_token,
            token_type="bearer",
        )
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to create anonymous patient session",
        )


@router.get("/me", response_model=PatientProfileResponse)
def get_my_profile(
    current_patient: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    """Retrieve the authenticated patient's profile and survey completion flags."""
    return _build_profile_response(current_patient, db)


@router.put("/me", response_model=PatientProfileResponse)
def update_my_profile(
    profile: PatientProfileUpdate,
    current_patient: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    """Update the authenticated patient's profile fields."""
    update_data = profile.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(current_patient, field, value)

    if update_data:
        current_patient.updated_at = datetime.now(timezone.utc)

    try:
        db.commit()
        db.refresh(current_patient)
        return _build_profile_response(current_patient, db)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Unable to update patient profile",
        )


@router.get("/me/doctors")
def get_my_assigned_doctors(
    current_patient: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    """Return active doctors assigned to the authenticated patient."""
    rows = (
        db.query(DoctorPatientAssignment, Doctor, User)
        .join(Doctor, Doctor.id == DoctorPatientAssignment.doctor_id)
        .join(User, User.id == Doctor.user_id)
        .filter(
            DoctorPatientAssignment.patient_id == current_patient.id,
            DoctorPatientAssignment.status == "active",
            Doctor.verification_status == "approved",
        )
        .order_by(DoctorPatientAssignment.assigned_at.desc())
        .all()
    )
    return {
        "patient_id": str(current_patient.id),
        "doctors": [
            {
                "assignment_id": str(assignment.id),
                "doctor_id": str(doctor.id),
                "doctor_name": doc_user.full_name,
                "qualification": doctor.qualification,
                "specialization": doctor.specialization,
                "verification_status": doctor.verification_status,
                "assigned_at": assignment.assigned_at.isoformat() if assignment.assigned_at else None,
                "status": assignment.status,
            }
            for assignment, doctor, doc_user in rows
        ],
    }


@router.post("/session/revoke", response_model=SessionRevokeResponse)
def revoke_current_session(
    session: PatientSession = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    """Revoke the currently authenticated patient session."""
    session.revoked_at = datetime.now(timezone.utc)
    db.commit()
    return SessionRevokeResponse(message="Session revoked successfully")
