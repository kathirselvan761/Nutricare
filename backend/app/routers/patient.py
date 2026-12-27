from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from app.database import get_db
from app.dependencies import (
    generate_access_token,
    get_current_patient,
    get_current_session,
    hash_token,
)
from app.models import (
    DietSurvey,
    Doctor,
    DoctorDietaryRecommendation,
    HealthSurvey,
    PatientSession,
    User,
)
from app.schemas import (
    AnonymousPatientResponse,
    PatientPhoneUpdateRequest,
    PatientProfileResponse,
    PatientProfileUpdate,
    PatientRecommendationMealResponse,
    PatientRecommendationResponse,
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
        phone_verified=False,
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
    if "phone_number" in update_data and update_data["phone_number"] is not None:
        duplicate_phone = (
            db.query(User.id)
            .filter(
                User.phone_number == update_data["phone_number"],
                User.id != current_patient.id,
            )
            .first()
        )
        if duplicate_phone:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This phone number is already associated with another account",
            )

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


@router.put("/me/phone", response_model=PatientProfileResponse)
def update_my_phone_number(
    payload: PatientPhoneUpdateRequest,
    current_patient: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    """Update the authenticated patient's phone number after validation and uniqueness check."""
    duplicate_phone = (
        db.query(User.id)
        .filter(
            User.phone_number == payload.phone_number,
            User.id != current_patient.id,
        )
        .first()
    )
    if duplicate_phone:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This phone number is already associated with another account",
        )

    current_patient.phone_number = payload.phone_number
    current_patient.updated_at = datetime.now(timezone.utc)
    try:
        db.commit()
        db.refresh(current_patient)
        return _build_profile_response(current_patient, db)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Unable to update phone number",
        )


@router.post("/session/revoke", response_model=SessionRevokeResponse)
def revoke_current_session(
    session: PatientSession = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    """Revoke the currently authenticated patient session."""
    session.revoked_at = datetime.now(timezone.utc)
    db.commit()
    return SessionRevokeResponse(message="Session revoked successfully")


def _require_patient_user(
    current_user: User = Depends(get_current_patient),
) -> User:
    if current_user.role != "patient":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patient privileges required",
        )
    return current_user


def _build_patient_recommendation_response(
    rec: DoctorDietaryRecommendation,
    doctor: Doctor | None,
    doctor_user: User | None,
) -> PatientRecommendationResponse:
    return PatientRecommendationResponse(
        recommendation_id=rec.id,
        title=rec.title,
        summary=rec.summary,
        dietary_objective=rec.dietary_objective,
        start_date=rec.start_date,
        end_date=rec.end_date,
        status=rec.status,
        doctor_comments=rec.doctor_comments,
        doctor_name=doctor_user.full_name if doctor_user else None,
        doctor_specialization=doctor.specialization if doctor else None,
        created_at=rec.created_at,
        submitted_at=rec.submitted_at,
        meals=[
            PatientRecommendationMealResponse.from_orm(meal)
            for meal in rec.meals
        ],
    )


@router.get("/me/recommendations", response_model=list[PatientRecommendationResponse])
def list_my_recommendations(
    current_patient: User = Depends(_require_patient_user),
    db: Session = Depends(get_db),
):
    """List submitted/updated doctor-authored dietary recommendations for the authenticated patient."""
    doctor_user_alias = aliased(User)
    rows = (
        db.query(DoctorDietaryRecommendation, Doctor, doctor_user_alias)
        .outerjoin(Doctor, DoctorDietaryRecommendation.doctor_id == Doctor.id)
        .outerjoin(doctor_user_alias, Doctor.user_id == doctor_user_alias.id)
        .filter(
            DoctorDietaryRecommendation.patient_id == current_patient.id,
            DoctorDietaryRecommendation.status.in_(("SUBMITTED", "UPDATED")),
        )
        .order_by(
            DoctorDietaryRecommendation.submitted_at.desc(),
            DoctorDietaryRecommendation.created_at.desc(),
            DoctorDietaryRecommendation.id.desc(),
        )
        .all()
    )
    return [
        _build_patient_recommendation_response(rec, doctor, doc_user)
        for rec, doctor, doc_user in rows
    ]


@router.get("/me/recommendations/{recommendation_id}", response_model=PatientRecommendationResponse)
def get_my_recommendation(
    recommendation_id: UUID,
    current_patient: User = Depends(_require_patient_user),
    db: Session = Depends(get_db),
):
    """Retrieve one submitted/updated doctor-authored dietary recommendation for the authenticated patient."""
    doctor_user_alias = aliased(User)
    row = (
        db.query(DoctorDietaryRecommendation, Doctor, doctor_user_alias)
        .outerjoin(Doctor, DoctorDietaryRecommendation.doctor_id == Doctor.id)
        .outerjoin(doctor_user_alias, Doctor.user_id == doctor_user_alias.id)
        .filter(
            DoctorDietaryRecommendation.id == recommendation_id,
            DoctorDietaryRecommendation.patient_id == current_patient.id,
            DoctorDietaryRecommendation.status.in_(("SUBMITTED", "UPDATED")),
        )
        .first()
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dietary recommendation not found",
        )
    rec, doctor, doc_user = row
    return _build_patient_recommendation_response(rec, doctor, doc_user)
