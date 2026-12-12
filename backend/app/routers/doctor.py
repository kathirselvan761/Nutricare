from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import hash_password, require_approved_doctor
from app.models import Doctor, User
from app.routers.auth import _issue_session_for_user
from app.schemas import (
    DoctorRegisterRequest,
    DoctorRegisterResponse,
    DoctorSummaryResponse,
)

router = APIRouter(
    prefix="/api/doctors",
    tags=["Doctors"],
)


def build_doctor_summary(doctor: Doctor, user: User) -> DoctorSummaryResponse:
    return DoctorSummaryResponse(
        doctor_id=doctor.id,
        user_id=user.id,
        full_name=user.full_name,
        email=user.email,
        phone_number=user.phone_number,
        qualification=doctor.qualification,
        specialization=doctor.specialization,
        license_number=doctor.license_number,
        verification_status=doctor.verification_status or "pending",
        created_at=doctor.created_at,
    )


@router.post("/register", response_model=DoctorRegisterResponse)
def register_doctor(
    payload: DoctorRegisterRequest,
    db: Session = Depends(get_db),
):
    """Register a new doctor with verification_status='pending'."""
    existing_email = (
        db.query(User)
        .filter(func.lower(User.email) == payload.email)
        .first()
    )
    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    existing_license = (
        db.query(Doctor)
        .filter(func.lower(Doctor.license_number) == payload.license_number.lower())
        .first()
    )
    if existing_license:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A doctor with this license number is already registered",
        )

    user = User(
        full_name=payload.full_name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        phone_number=payload.phone_number.strip() if payload.phone_number else None,
        role="doctor",
        is_active=True,
    )

    try:
        db.add(user)
        db.flush()

        doctor = Doctor(
            user_id=user.id,
            qualification=payload.qualification,
            specialization=payload.specialization,
            license_number=payload.license_number,
            verification_status="pending",
        )
        db.add(doctor)
        db.flush()

        raw_token = _issue_session_for_user(user, db)
        db.commit()
        db.refresh(user)
        db.refresh(doctor)

        summary = build_doctor_summary(doctor, user)
        return DoctorRegisterResponse(
            doctor_id=doctor.id,
            user_id=user.id,
            access_token=raw_token,
            token_type="bearer",
            verification_status=summary.verification_status,
            doctor=summary,
        )
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to register doctor (email or license number may already exist)",
        )


@router.get("/me", response_model=DoctorSummaryResponse)
def get_my_doctor_profile(
    context: tuple[User, Doctor] = Depends(require_approved_doctor),
):
    """Protected Doctor Portal endpoint accessible only to admin-approved doctors."""
    user, doctor = context
    return build_doctor_summary(doctor, user)
