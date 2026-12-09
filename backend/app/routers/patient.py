from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import (
    generate_access_token,
    get_current_session,
    hash_token,
)
from app.models import PatientSession, User
from app.schemas import AnonymousPatientResponse, SessionRevokeResponse

SESSION_TTL_DAYS = 90

router = APIRouter(
    prefix="/api/patients",
    tags=["Patient Sessions"],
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


@router.post("/session/revoke", response_model=SessionRevokeResponse)
def revoke_current_session(
    session: PatientSession = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    """Revoke the currently authenticated patient session."""
    session.revoked_at = datetime.now(timezone.utc)
    db.commit()
    return SessionRevokeResponse(message="Session revoked successfully")
