import hashlib
import secrets
from datetime import datetime, timezone
from typing import Optional

import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Doctor, PatientSession, User

bearer_scheme = HTTPBearer(auto_error=False)


def generate_access_token() -> str:
    """Generate a cryptographically secure random URL-safe access token."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Return the SHA-256 hex digest of a raw access token."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, password_hash: Optional[str]) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    if not password_hash:
        return False
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            password_hash.encode("utf-8"),
        )
    except ValueError:
        return False


def _unauthorized(detail: str = "Invalid or expired session token") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def _get_authenticated_context(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> tuple[User, PatientSession]:
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials
    ):
        raise _unauthorized("Missing or invalid authorization header")

    token_digest = hash_token(credentials.credentials)

    session = (
        db.query(PatientSession)
        .filter(PatientSession.token_hash == token_digest)
        .first()
    )
    if not session:
        raise _unauthorized("Invalid session token")

    if session.revoked_at is not None:
        raise _unauthorized("Session has been revoked")

    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if expires_at <= datetime.now(timezone.utc):
        raise _unauthorized("Session has expired")

    patient = db.query(User).filter(User.id == session.patient_id).first()
    if not patient or not patient.is_active:
        raise _unauthorized("Inactive or missing patient account")

    return patient, session


def get_current_patient(
    context: tuple[User, PatientSession] = Depends(_get_authenticated_context),
) -> User:
    """Return the authenticated active User record."""
    return context[0]


def require_patient(
    current_user: User = Depends(get_current_patient),
) -> User:
    """Verify the authenticated user has patient role."""
    if current_user.role != "patient":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patient privileges required",
        )
    return current_user


def get_current_session(
    context: tuple[User, PatientSession] = Depends(_get_authenticated_context),
) -> PatientSession:
    """Return the authenticated active PatientSession record."""
    return context[1]


def require_admin(
    current_user: User = Depends(get_current_patient),
) -> User:
    """Verify the authenticated user has admin role."""
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return current_user


def require_approved_doctor(
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
) -> tuple[User, Doctor]:
    """Verify the authenticated user is an approved doctor."""
    if current_user.role != "doctor":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Doctor privileges required",
        )

    doctor = db.query(Doctor).filter(Doctor.user_id == current_user.id).first()
    if not doctor:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Doctor profile not found",
        )
    if doctor.verification_status == "rejected":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Doctor registration was rejected by admin",
        )
    if doctor.verification_status != "approved":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Doctor account is pending admin approval",
        )

    return current_user, doctor
