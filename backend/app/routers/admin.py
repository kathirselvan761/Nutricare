from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import (
    get_current_session,
    require_admin,
    verify_password,
)
from app.models import DietSurvey, HealthSurvey, PatientSession, User
from app.routers.auth import _issue_session_for_user
from app.schemas import (
    AdminAuthResponse,
    AdminLoginRequest,
    AdminOverviewResponse,
    AdminProfileResponse,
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
