from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import (
    generate_access_token,
    get_current_patient,
    get_current_session,
    hash_password,
    hash_token,
    verify_password,
)
from app.models import PatientSession, User
from app.routers.patient import SESSION_TTL_DAYS, _build_profile_response
from app.schemas import (
    AuthLoginRequest,
    AuthRegisterRequest,
    AuthResponse,
    ChangePasswordRequest,
    SessionRevokeResponse,
)

router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"],
)


def _issue_session_for_user(user: User, db: Session) -> str:
    raw_token = generate_access_token()
    session = PatientSession(
        patient_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=datetime.now(timezone.utc) + timedelta(days=SESSION_TTL_DAYS),
    )
    db.add(session)
    return raw_token


@router.post("/register", response_model=AuthResponse)
def register_patient(
    payload: AuthRegisterRequest,
    db: Session = Depends(get_db),
):
    """Register a new patient with email and password, returning a session token and profile."""
    existing = (
        db.query(User)
        .filter(func.lower(User.email) == payload.email)
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    patient = User(
        full_name=payload.full_name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        phone_number=payload.phone_number.strip() if payload.phone_number else None,
        role="patient",
        is_active=True,
    )

    try:
        db.add(patient)
        db.flush()
        raw_token = _issue_session_for_user(patient, db)
        profile = _build_profile_response(patient, db)
        db.commit()
        db.refresh(patient)
        return AuthResponse(
            patient_id=patient.id,
            access_token=raw_token,
            token_type="bearer",
            profile=profile,
        )
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to register patient (email may already exist)",
        )
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to complete patient registration",
        )


@router.post("/login", response_model=AuthResponse)
def login_patient(
    payload: AuthLoginRequest,
    db: Session = Depends(get_db),
):
    """Authenticate an existing patient by email and password without creating a new user."""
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

    raw_token = _issue_session_for_user(user, db)
    db.commit()
    db.refresh(user)

    return AuthResponse(
        patient_id=user.id,
        access_token=raw_token,
        token_type="bearer",
        profile=_build_profile_response(user, db),
    )


@router.post("/link-anonymous", response_model=AuthResponse)
def link_anonymous_to_registered_account(
    payload: AuthRegisterRequest,
    current_patient: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    """Safely upgrade an anonymous patient record to a registered account, preserving existing surveys."""
    if current_patient.email is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This patient account is already registered",
        )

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

    current_patient.full_name = payload.full_name
    current_patient.email = payload.email
    current_patient.password_hash = hash_password(payload.password)
    if payload.phone_number:
        current_patient.phone_number = payload.phone_number.strip()
    current_patient.updated_at = datetime.now(timezone.utc)

    raw_token = _issue_session_for_user(current_patient, db)
    db.commit()
    db.refresh(current_patient)

    return AuthResponse(
        patient_id=current_patient.id,
        access_token=raw_token,
        token_type="bearer",
        profile=_build_profile_response(current_patient, db),
    )


@router.post("/change-password", response_model=SessionRevokeResponse)
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_patient),
    current_session: PatientSession = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    """Securely change the authenticated user's password and revoke other active sessions."""
    if not current_user.password_hash:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password change is only available for registered accounts",
        )

    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )

    try:
        now = datetime.now(timezone.utc)
        current_user.password_hash = hash_password(payload.new_password)
        current_user.updated_at = now
        (
            db.query(PatientSession)
            .filter(
                PatientSession.patient_id == current_user.id,
                PatientSession.id != current_session.id,
                PatientSession.revoked_at.is_(None),
            )
            .update({"revoked_at": now}, synchronize_session=False)
        )
        db.commit()
        return SessionRevokeResponse(
            message="Password updated successfully. Other active sessions have been signed out."
        )
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update password",
        )
