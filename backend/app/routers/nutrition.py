from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_patient, require_approved_doctor
from app.models import Doctor, NutritionalFood, User
from app.routers.doctor import _get_assigned_patient_or_403
from app.routers.patient import _require_patient_user
from app.schemas.nutritional_engine import (
    NutritionalAnalysisResponse,
    NutritionalEngineStatusResponse,
    NutritionalFoodResponse,
)
from app.services.nutritional_engine import (
    ENGINE_VERSION,
    MEAL_CATEGORIES,
    ensure_verified_foods_seeded,
    generate_and_persist_nutritional_analysis,
    get_latest_nutritional_analysis,
)

router = APIRouter(tags=["Nutritional Recommendation Engine"])


@router.get("/api/nutrition/engine/status", response_model=NutritionalEngineStatusResponse)
def get_nutritional_engine_status(db: Session = Depends(get_db)):
    """Return Nutritional Recommendation Engine status (independent of external ML models)."""
    ensure_verified_foods_seeded(db)
    foods = db.query(NutritionalFood).filter(NutritionalFood.verification_status == "verified").all()
    sources = sorted({f.data_source for f in foods})
    return NutritionalEngineStatusResponse(
        status="available",
        engine_version=ENGINE_VERSION,
        verified_food_count=len(foods),
        data_sources=sources,
        meal_categories=list(MEAL_CATEGORIES),
        independent_of_ml_models=True,
        clinical_disclaimer=(
            "Nutritional Recommendation Engine provides decision-support suggestions "
            "from verified food composition data and is independent of research ML models."
        ),
    )


@router.get("/api/nutrition/foods", response_model=list[NutritionalFoodResponse])
def list_verified_nutritional_foods(
    dietary_category: str | None = Query(default=None),
    meal_category: str | None = Query(default=None),
    cuisine: str | None = Query(default=None),
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    """List verified nutritional foods from the structured food database."""
    ensure_verified_foods_seeded(db)
    query = db.query(NutritionalFood).filter(NutritionalFood.verification_status == "verified")
    if dietary_category:
        query = query.filter(NutritionalFood.dietary_category == dietary_category)
    if cuisine:
        query = query.filter(NutritionalFood.cuisine.ilike(f"%{cuisine.strip()}%"))
    foods = query.order_by(NutritionalFood.food_name.asc()).all()
    if meal_category:
        foods = [f for f in foods if meal_category in (f.meal_categories or [])]
    return foods


@router.post(
    "/api/doctors/patients/{patient_id}/nutritional-analysis",
    response_model=NutritionalAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
)
def run_patient_nutritional_analysis_for_doctor(
    patient_id: UUID,
    context: tuple[User, Doctor] = Depends(require_approved_doctor),
    db: Session = Depends(get_db),
):
    """Run and persist Nutritional Recommendation Engine analysis for an assigned patient."""
    doctor_user, doctor = context
    _, patient = _get_assigned_patient_or_403(doctor, patient_id, db)
    return generate_and_persist_nutritional_analysis(
        patient=patient,
        requested_by_user_id=doctor_user.id,
        db=db,
    )


@router.get(
    "/api/doctors/patients/{patient_id}/nutritional-analysis",
    response_model=NutritionalAnalysisResponse,
)
def get_patient_nutritional_analysis_for_doctor(
    patient_id: UUID,
    context: tuple[User, Doctor] = Depends(require_approved_doctor),
    db: Session = Depends(get_db),
):
    """Retrieve latest Nutritional Recommendation Engine analysis for an assigned patient."""
    _, doctor = context
    _, patient = _get_assigned_patient_or_403(doctor, patient_id, db)
    latest = get_latest_nutritional_analysis(patient=patient, db=db)
    if latest is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No nutritional analysis generated yet for this patient",
        )
    return latest


@router.post(
    "/api/patients/me/nutritional-analysis",
    response_model=NutritionalAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
)
def run_my_nutritional_analysis(
    current_patient: User = Depends(_require_patient_user),
    db: Session = Depends(get_db),
):
    """Allow an authenticated patient to run Nutritional Recommendation Engine on their own profile."""
    return generate_and_persist_nutritional_analysis(
        patient=current_patient,
        requested_by_user_id=current_patient.id,
        db=db,
    )


@router.get(
    "/api/patients/me/nutritional-analysis",
    response_model=NutritionalAnalysisResponse,
)
def get_my_nutritional_analysis(
    current_patient: User = Depends(_require_patient_user),
    db: Session = Depends(get_db),
):
    """Retrieve the authenticated patient's latest Nutritional Recommendation Engine analysis."""
    latest = get_latest_nutritional_analysis(patient=current_patient, db=db)
    if latest is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No nutritional analysis generated yet",
        )
    return latest
