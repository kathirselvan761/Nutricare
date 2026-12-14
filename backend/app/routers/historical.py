from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_patient, require_approved_doctor
from app.models import (
    Doctor,
    PatientFoodLog,
    PatientPreference,
    PatientQuarterlyHealthSnapshot,
    PatientWeeklyCompliance,
    User,
)
from app.routers.doctor import _get_assigned_patient_or_403
from app.schemas import (
    PatientFoodLogCreate,
    PatientFoodLogResponse,
    PatientPreferenceResponse,
    PatientPreferenceUpsert,
    PatientQuarterlyHealthSnapshotResponse,
    PatientWeeklyComplianceResponse,
)

router = APIRouter(tags=["Patient History & Preferences"])


@router.get("/api/patients/me/preferences", response_model=PatientPreferenceResponse)
def get_my_preferences(
    current_patient: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    pref = (
        db.query(PatientPreference)
        .filter(PatientPreference.patient_id == current_patient.id)
        .first()
    )
    if not pref:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient preferences not found",
        )
    return pref


@router.put("/api/patients/me/preferences", response_model=PatientPreferenceResponse)
def upsert_my_preferences(
    payload: PatientPreferenceUpsert,
    current_patient: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    pref = (
        db.query(PatientPreference)
        .filter(PatientPreference.patient_id == current_patient.id)
        .first()
    )
    now = datetime.now(timezone.utc)
    if pref is None:
        pref = PatientPreference(
            patient_id=current_patient.id,
            fitness_goal=payload.fitness_goal,
            cuisine_preferences=payload.cuisine_preferences,
            dietary_notes=payload.dietary_notes,
            created_at=now,
            updated_at=now,
        )
        db.add(pref)
    else:
        for field, value in payload.dict(exclude_unset=True).items():
            setattr(pref, field, value)
        pref.updated_at = now

    db.commit()
    db.refresh(pref)
    return pref


@router.post(
    "/api/patients/me/food-logs",
    response_model=PatientFoodLogResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_my_food_log(
    payload: PatientFoodLogCreate,
    current_patient: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    entry = PatientFoodLog(
        patient_id=current_patient.id,
        food_name=payload.food_name,
        cuisine_type=payload.cuisine_type.strip() if payload.cuisine_type else None,
        meal_category=payload.meal_category,
        consumed_at=payload.consumed_at,
        quantity_value=payload.quantity_value,
        quantity_unit=payload.quantity_unit.strip() if payload.quantity_unit else None,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


@router.get("/api/patients/me/food-logs", response_model=list[PatientFoodLogResponse])
def list_my_food_logs(
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    current_patient: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=422,
            detail="start_date cannot be after end_date",
        )
    query = db.query(PatientFoodLog).filter(PatientFoodLog.patient_id == current_patient.id)
    if start_date is not None:
        query = query.filter(PatientFoodLog.consumed_at >= start_date)
    if end_date is not None:
        query = query.filter(PatientFoodLog.consumed_at <= end_date)
    return query.order_by(PatientFoodLog.consumed_at.desc()).all()


@router.delete("/api/patients/me/food-logs/{log_id}")
def delete_my_food_log(
    log_id: UUID,
    current_patient: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    entry = db.query(PatientFoodLog).filter(PatientFoodLog.id == log_id).first()
    if not entry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Food log not found")
    if entry.patient_id != current_patient.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete another patient's food log",
        )
    db.delete(entry)
    db.commit()
    return {"deleted": True, "id": str(log_id)}


@router.get(
    "/api/patients/me/compliance-history",
    response_model=list[PatientWeeklyComplianceResponse],
)
def list_my_compliance_history(
    current_patient: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    return (
        db.query(PatientWeeklyCompliance)
        .filter(PatientWeeklyCompliance.patient_id == current_patient.id)
        .order_by(
            PatientWeeklyCompliance.iso_year.desc(),
            PatientWeeklyCompliance.week_of_year.desc(),
        )
        .all()
    )


@router.get(
    "/api/patients/me/health-snapshots",
    response_model=list[PatientQuarterlyHealthSnapshotResponse],
)
def list_my_health_snapshots(
    current_patient: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    return (
        db.query(PatientQuarterlyHealthSnapshot)
        .filter(PatientQuarterlyHealthSnapshot.patient_id == current_patient.id)
        .order_by(
            PatientQuarterlyHealthSnapshot.snapshot_year.desc(),
            PatientQuarterlyHealthSnapshot.quarter.desc(),
        )
        .all()
    )


# ---------------------------------------------------------------------------
# Doctor Read-Only Endpoints for Assigned Patients
# ---------------------------------------------------------------------------


@router.get(
    "/api/doctors/patients/{patient_id}/preferences",
    response_model=PatientPreferenceResponse,
)
def doctor_get_patient_preferences(
    patient_id: UUID,
    doctor_and_user: tuple[Doctor, User] = Depends(require_approved_doctor),
    db: Session = Depends(get_db),
):
    _, doctor = doctor_and_user
    _get_assigned_patient_or_403(doctor, patient_id, db)
    pref = (
        db.query(PatientPreference)
        .filter(PatientPreference.patient_id == patient_id)
        .first()
    )
    if not pref:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient preferences not found",
        )
    return pref


@router.get(
    "/api/doctors/patients/{patient_id}/food-logs",
    response_model=list[PatientFoodLogResponse],
)
def doctor_list_patient_food_logs(
    patient_id: UUID,
    doctor_and_user: tuple[Doctor, User] = Depends(require_approved_doctor),
    db: Session = Depends(get_db),
):
    _, doctor = doctor_and_user
    _get_assigned_patient_or_403(doctor, patient_id, db)
    return (
        db.query(PatientFoodLog)
        .filter(PatientFoodLog.patient_id == patient_id)
        .order_by(PatientFoodLog.consumed_at.desc())
        .all()
    )


@router.get(
    "/api/doctors/patients/{patient_id}/compliance-history",
    response_model=list[PatientWeeklyComplianceResponse],
)
def doctor_list_patient_compliance_history(
    patient_id: UUID,
    doctor_and_user: tuple[Doctor, User] = Depends(require_approved_doctor),
    db: Session = Depends(get_db),
):
    _, doctor = doctor_and_user
    _get_assigned_patient_or_403(doctor, patient_id, db)
    return (
        db.query(PatientWeeklyCompliance)
        .filter(PatientWeeklyCompliance.patient_id == patient_id)
        .order_by(
            PatientWeeklyCompliance.iso_year.desc(),
            PatientWeeklyCompliance.week_of_year.desc(),
        )
        .all()
    )


@router.get(
    "/api/doctors/patients/{patient_id}/health-snapshots",
    response_model=list[PatientQuarterlyHealthSnapshotResponse],
)
def doctor_list_patient_health_snapshots(
    patient_id: UUID,
    doctor_and_user: tuple[Doctor, User] = Depends(require_approved_doctor),
    db: Session = Depends(get_db),
):
    _, doctor = doctor_and_user
    _get_assigned_patient_or_403(doctor, patient_id, db)
    return (
        db.query(PatientQuarterlyHealthSnapshot)
        .filter(PatientQuarterlyHealthSnapshot.patient_id == patient_id)
        .order_by(
            PatientQuarterlyHealthSnapshot.snapshot_year.desc(),
            PatientQuarterlyHealthSnapshot.quarter.desc(),
        )
        .all()
    )
