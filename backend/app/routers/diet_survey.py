from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from uuid import UUID

from app.database import get_db
from app.dependencies import get_current_patient
from app.models import DietSurvey, User
from app.schemas import DietSurveyCreate, DietSurveyResponse, DietSurveyUpdate

router = APIRouter(
    prefix="/api/diet-surveys",
    tags=["Dietary Survey"]
)


def _ensure_patient_role(user: User) -> None:
    if user.role != "patient":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patient privileges required",
        )


# POST: Save dietary survey
@router.post("/", response_model=DietSurveyResponse)
def create_diet_survey(
    survey: DietSurveyCreate,
    current_patient: User = Depends(get_current_patient),
    db: Session = Depends(get_db)
):
    _ensure_patient_role(current_patient)
    survey_data = survey.dict(exclude={"patient_id"})

    db_survey = DietSurvey(
        patient_id=current_patient.id,
        **survey_data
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
            detail="Unable to save dietary survey"
        )


# GET: Retrieve latest dietary survey
@router.get("/{patient_id}", response_model=DietSurveyResponse)
def get_diet_survey(
    patient_id: UUID,
    current_patient: User = Depends(get_current_patient),
    db: Session = Depends(get_db)
):
    if patient_id != current_patient.id:
        raise HTTPException(
            status_code=403,
            detail="Not authorized to access this dietary survey"
        )

    survey = (
        db.query(DietSurvey)
        .filter(DietSurvey.patient_id == current_patient.id)
        .order_by(DietSurvey.created_at.desc())
        .first()
    )

    if not survey:
        raise HTTPException(
            status_code=404,
            detail="Dietary survey not found"
        )

    return survey


# PUT: Update latest dietary survey for a patient
@router.put("/{patient_id}", response_model=DietSurveyResponse)
def update_diet_survey(
    patient_id: UUID,
    survey: DietSurveyUpdate,
    current_patient: User = Depends(get_current_patient),
    db: Session = Depends(get_db)
):
    if patient_id != current_patient.id:
        raise HTTPException(
            status_code=403,
            detail="Not authorized to update this dietary survey"
        )

    if survey.patient_id is not None and survey.patient_id != current_patient.id:
        raise HTTPException(
            status_code=422,
            detail="Patient ID in URL and request body do not match"
        )

    existing_survey = (
        db.query(DietSurvey)
        .filter(DietSurvey.patient_id == current_patient.id)
        .order_by(DietSurvey.created_at.desc())
        .first()
    )

    if not existing_survey:
        raise HTTPException(
            status_code=404,
            detail="Dietary survey not found"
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
            detail="Unable to update dietary survey"
        )