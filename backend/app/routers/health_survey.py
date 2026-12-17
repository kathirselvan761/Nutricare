from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_patient
from app.models import HealthSurvey, User
from app.schemas import HealthSurveyCreate, HealthSurveyResponse, HealthSurveyUpdate

router = APIRouter(
    prefix="/api/health-surveys",
    tags=["Health Survey"],
)


def _ensure_patient_role(user: User) -> None:
    if user.role != "patient":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patient privileges required",
        )


# POST: Save health survey
@router.post("/", response_model=HealthSurveyResponse)
def create_health_survey(
    survey: HealthSurveyCreate,
    current_patient: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    _ensure_patient_role(current_patient)
    survey_data = survey.dict(exclude={"patient_id"})
    db_survey = HealthSurvey(
        patient_id=current_patient.id,
        **survey_data,
    )

    try:
        db.add(db_survey)
        db.commit()
        db.refresh(db_survey)
        return db_survey

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Unable to save health survey",
        )


# GET: Retrieve latest health survey
@router.get("/{patient_id}", response_model=HealthSurveyResponse)
def get_health_survey(
    patient_id: UUID,
    current_patient: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    if patient_id != current_patient.id:
        raise HTTPException(
            status_code=403,
            detail="Not authorized to access this health survey",
        )

    survey = (
        db.query(HealthSurvey)
        .filter(HealthSurvey.patient_id == current_patient.id)
        .order_by(HealthSurvey.created_at.desc())
        .first()
    )

    if not survey:
        raise HTTPException(
            status_code=404,
            detail="Health survey not found",
        )

    return survey


# PUT: Update latest health survey for a patient
@router.put("/{patient_id}", response_model=HealthSurveyResponse)
def update_health_survey(
    patient_id: UUID,
    survey: HealthSurveyUpdate,
    current_patient: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    if patient_id != current_patient.id:
        raise HTTPException(
            status_code=403,
            detail="Not authorized to update this health survey",
        )

    if survey.patient_id is not None and survey.patient_id != current_patient.id:
        raise HTTPException(
            status_code=422,
            detail="Patient ID in URL and request body do not match",
        )

    existing_survey = (
        db.query(HealthSurvey)
        .filter(HealthSurvey.patient_id == current_patient.id)
        .order_by(HealthSurvey.created_at.desc())
        .first()
    )

    if not existing_survey:
        raise HTTPException(
            status_code=404,
            detail="Health survey not found",
        )

    update_data = survey.dict(exclude_unset=True, exclude={"patient_id"})
    for field, value in update_data.items():
        setattr(existing_survey, field, value)

    try:
        db.commit()
        db.refresh(existing_survey)
        return existing_survey

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Unable to update health survey",
        )
