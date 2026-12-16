from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import (
    get_current_session,
    hash_password,
    require_approved_doctor,
    verify_password,
)
from app.models import (
    AiPrediction,
    DietSurvey,
    Doctor,
    DoctorDietaryRecommendation,
    DoctorPatientAssignment,
    DoctorRecommendationMeal,
    HealthSurvey,
    Notification,
    PatientSession,
    User,
)
from app.services.fcm_service import send_fcm_notification_to_user
from app.routers.ai_prediction import _parse_food_prediction_result
from app.routers.auth import _issue_session_for_user
from app.schemas import (
    AssignedPatientDetailResponse,
    AssignedPatientResponse,
    DietSurveyResponse,
    DoctorAuthResponse,
    DoctorLoginRequest,
    DoctorRecommendationCreateRequest,
    DoctorRecommendationMealInput,
    DoctorRecommendationResponse,
    DoctorRecommendationUpdateRequest,
    DoctorRegisterRequest,
    DoctorRegisterResponse,
    DoctorSummaryResponse,
    FoodPredictionHistoryItem,
    FoodPredictionHistoryResponse,
    HealthSurveyResponse,
    SessionRevokeResponse,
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


def _build_assigned_patient_summary(
    assignment: DoctorPatientAssignment,
    patient: User,
    db: Session,
) -> AssignedPatientResponse:
    has_health = (
        db.query(HealthSurvey.id)
        .filter(HealthSurvey.patient_id == patient.id)
        .first()
        is not None
    )
    has_diet = (
        db.query(DietSurvey.id)
        .filter(DietSurvey.patient_id == patient.id)
        .first()
        is not None
    )
    return AssignedPatientResponse(
        patient_id=patient.id,
        full_name=patient.full_name,
        email=patient.email,
        phone_number=patient.phone_number,
        assigned_at=assignment.assigned_at,
        assignment_status=assignment.status or "active",
        health_survey_completed=has_health,
        diet_survey_completed=has_diet,
    )


def _get_assigned_patient_or_403(
    doctor: Doctor,
    patient_id: UUID,
    db: Session,
) -> tuple[DoctorPatientAssignment, User]:
    row = (
        db.query(DoctorPatientAssignment, User)
        .join(User, DoctorPatientAssignment.patient_id == User.id)
        .filter(
            DoctorPatientAssignment.doctor_id == doctor.id,
            DoctorPatientAssignment.patient_id == patient_id,
            DoctorPatientAssignment.status == "active",
        )
        .first()
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patient is not assigned to this doctor",
        )
    return row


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


@router.post("/login", response_model=DoctorAuthResponse)
def login_doctor(
    payload: DoctorLoginRequest,
    db: Session = Depends(get_db),
):
    """Authenticate an admin-approved doctor by email and password."""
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

    if user.role != "doctor":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Doctor privileges required",
        )

    doctor = db.query(Doctor).filter(Doctor.user_id == user.id).first()
    if not doctor or doctor.verification_status != "approved":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Doctor account is pending admin approval",
        )

    raw_token = _issue_session_for_user(user, db)
    db.commit()
    db.refresh(user)
    db.refresh(doctor)

    summary = build_doctor_summary(doctor, user)
    return DoctorAuthResponse(
        doctor_id=doctor.id,
        user_id=user.id,
        access_token=raw_token,
        token_type="bearer",
        verification_status=summary.verification_status,
        doctor=summary,
    )


@router.post("/logout", response_model=SessionRevokeResponse)
def logout_doctor(
    context: tuple[User, Doctor] = Depends(require_approved_doctor),
    session: PatientSession = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    """Revoke the current approved doctor session."""
    session.revoked_at = datetime.now(timezone.utc)
    db.commit()
    return SessionRevokeResponse(message="Doctor session revoked successfully")


@router.get("/me", response_model=DoctorSummaryResponse)
def get_my_doctor_profile(
    context: tuple[User, Doctor] = Depends(require_approved_doctor),
):
    """Protected Doctor Portal endpoint accessible only to admin-approved doctors."""
    user, doctor = context
    return build_doctor_summary(doctor, user)


@router.get("/patients", response_model=list[AssignedPatientResponse])
def list_assigned_patients(
    context: tuple[User, Doctor] = Depends(require_approved_doctor),
    db: Session = Depends(get_db),
):
    """List all active patients assigned to the authenticated doctor."""
    _, doctor = context
    rows = (
        db.query(DoctorPatientAssignment, User)
        .join(User, DoctorPatientAssignment.patient_id == User.id)
        .filter(
            DoctorPatientAssignment.doctor_id == doctor.id,
            DoctorPatientAssignment.status == "active",
        )
        .order_by(DoctorPatientAssignment.assigned_at.desc())
        .all()
    )
    return [_build_assigned_patient_summary(assignment, patient, db) for assignment, patient in rows]


@router.get("/patients/{patient_id}", response_model=AssignedPatientDetailResponse)
def get_assigned_patient_details(
    patient_id: UUID,
    context: tuple[User, Doctor] = Depends(require_approved_doctor),
    db: Session = Depends(get_db),
):
    """Retrieve assigned patient profile along with latest health and dietary surveys."""
    _, doctor = context
    assignment, patient = _get_assigned_patient_or_403(doctor, patient_id, db)

    health_survey = (
        db.query(HealthSurvey)
        .filter(HealthSurvey.patient_id == patient.id)
        .order_by(HealthSurvey.created_at.desc())
        .first()
    )
    diet_survey = (
        db.query(DietSurvey)
        .filter(DietSurvey.patient_id == patient.id)
        .order_by(DietSurvey.created_at.desc())
        .first()
    )

    return AssignedPatientDetailResponse(
        patient=_build_assigned_patient_summary(assignment, patient, db),
        health_survey=HealthSurveyResponse.from_orm(health_survey) if health_survey else None,
        diet_survey=DietSurveyResponse.from_orm(diet_survey) if diet_survey else None,
    )


@router.get("/patients/{patient_id}/health-survey", response_model=HealthSurveyResponse)
def get_assigned_patient_health_survey(
    patient_id: UUID,
    context: tuple[User, Doctor] = Depends(require_approved_doctor),
    db: Session = Depends(get_db),
):
    """Retrieve the latest health survey for an assigned patient (read-only)."""
    _, doctor = context
    _, patient = _get_assigned_patient_or_403(doctor, patient_id, db)

    survey = (
        db.query(HealthSurvey)
        .filter(HealthSurvey.patient_id == patient.id)
        .order_by(HealthSurvey.created_at.desc())
        .first()
    )
    if not survey:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Health survey not found",
        )
    return survey


@router.get("/patients/{patient_id}/diet-survey", response_model=DietSurveyResponse)
def get_assigned_patient_diet_survey(
    patient_id: UUID,
    context: tuple[User, Doctor] = Depends(require_approved_doctor),
    db: Session = Depends(get_db),
):
    """Retrieve the latest dietary survey for an assigned patient (read-only)."""
    _, doctor = context
    _, patient = _get_assigned_patient_or_403(doctor, patient_id, db)

    survey = (
        db.query(DietSurvey)
        .filter(DietSurvey.patient_id == patient.id)
        .order_by(DietSurvey.created_at.desc())
        .first()
    )
    if not survey:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dietary survey not found",
        )
    return survey


@router.get(
    "/patients/{patient_id}/ai-research/food-predictions",
    response_model=FoodPredictionHistoryResponse,
)
def get_assigned_patient_food_research_predictions(
    patient_id: UUID,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    context: tuple[User, Doctor] = Depends(require_approved_doctor),
    db: Session = Depends(get_db),
):
    """Read-only Food Recommendation research history for an assigned patient."""
    _, doctor = context
    _get_assigned_patient_or_403(doctor, patient_id, db)

    base_query = db.query(AiPrediction).filter(
        AiPrediction.patient_id == patient_id,
        AiPrediction.model_name == "food_recommendation",
    )
    total = base_query.count()
    rows = (
        base_query.order_by(AiPrediction.created_at.desc(), AiPrediction.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    items: list[FoodPredictionHistoryItem] = []
    for row in rows:
        raw_result = row.prediction_result if isinstance(row.prediction_result, dict) else {}
        parsed = _parse_food_prediction_result(raw_result)
        items.append(
            FoodPredictionHistoryItem(
                prediction_id=row.id,
                model_name=row.model_name,
                prediction_status=row.prediction_status,
                predicted_class=parsed.prediction if parsed else None,
                predicted_label=parsed.predicted_label if parsed else None,
                prediction_probability=parsed.order_probability if parsed else None,
                interpretation=(
                    parsed.interpretation
                    if parsed
                    else "Synthetic food ordering prediction. Not nutritional suitability."
                ),
                research_only=True,
                clinical_use_allowed=False,
                created_at=row.created_at,
            )
        )

    return FoodPredictionHistoryResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
        has_more=(offset + len(items)) < total,
        research_only=True,
    )


def _get_doctor_recommendation_or_error(
    doctor: Doctor,
    patient_id: UUID,
    recommendation_id: UUID,
    db: Session,
) -> DoctorDietaryRecommendation:
    rec = (
        db.query(DoctorDietaryRecommendation)
        .filter(DoctorDietaryRecommendation.id == recommendation_id)
        .first()
    )
    if not rec:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dietary recommendation not found",
        )
    if rec.doctor_id != doctor.id or rec.patient_id != patient_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied for this dietary recommendation",
        )
    return rec


def _build_meal_models(
    recommendation_id: UUID,
    meals: list[DoctorRecommendationMealInput],
) -> list[DoctorRecommendationMeal]:
    rows: list[DoctorRecommendationMeal] = []
    for idx, meal in enumerate(meals):
        rows.append(
            DoctorRecommendationMeal(
                recommendation_id=recommendation_id,
                meal_type=meal.meal_type,
                meal_time=meal.meal_time,
                food_name=meal.food_name,
                quantity=meal.quantity,
                unit=meal.unit,
                preparation_notes=meal.preparation_notes,
                additional_notes=meal.additional_notes,
                sort_order=meal.sort_order if meal.sort_order is not None else idx,
            )
        )
    return rows


@router.post(
    "/patients/{patient_id}/recommendations",
    response_model=DoctorRecommendationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_doctor_recommendation(
    patient_id: UUID,
    payload: DoctorRecommendationCreateRequest,
    context: tuple[User, Doctor] = Depends(require_approved_doctor),
    db: Session = Depends(get_db),
):
    """Create a doctor-authored dietary recommendation draft for an assigned patient."""
    _, doctor = context
    _get_assigned_patient_or_403(doctor, patient_id, db)

    now = datetime.now(timezone.utc)
    rec = DoctorDietaryRecommendation(
        patient_id=patient_id,
        doctor_id=doctor.id,
        title=payload.title,
        summary=payload.summary,
        dietary_objective=payload.dietary_objective,
        start_date=payload.start_date,
        end_date=payload.end_date,
        status="DRAFT",
        doctor_comments=payload.doctor_comments,
        created_at=now,
        updated_at=now,
    )
    db.add(rec)
    db.flush()

    for meal_row in _build_meal_models(rec.id, payload.meals):
        db.add(meal_row)

    db.commit()
    db.refresh(rec)
    return rec


@router.get(
    "/patients/{patient_id}/recommendations",
    response_model=list[DoctorRecommendationResponse],
)
def list_doctor_recommendations(
    patient_id: UUID,
    context: tuple[User, Doctor] = Depends(require_approved_doctor),
    db: Session = Depends(get_db),
):
    """List doctor-authored dietary recommendations for an assigned patient."""
    _, doctor = context
    _get_assigned_patient_or_403(doctor, patient_id, db)

    return (
        db.query(DoctorDietaryRecommendation)
        .filter(
            DoctorDietaryRecommendation.patient_id == patient_id,
            DoctorDietaryRecommendation.doctor_id == doctor.id,
        )
        .order_by(
            DoctorDietaryRecommendation.created_at.desc(),
            DoctorDietaryRecommendation.id.desc(),
        )
        .all()
    )


@router.get(
    "/patients/{patient_id}/recommendations/{recommendation_id}",
    response_model=DoctorRecommendationResponse,
)
def get_doctor_recommendation(
    patient_id: UUID,
    recommendation_id: UUID,
    context: tuple[User, Doctor] = Depends(require_approved_doctor),
    db: Session = Depends(get_db),
):
    """Retrieve a specific doctor-authored dietary recommendation."""
    _, doctor = context
    _get_assigned_patient_or_403(doctor, patient_id, db)
    return _get_doctor_recommendation_or_error(doctor, patient_id, recommendation_id, db)


@router.put(
    "/patients/{patient_id}/recommendations/{recommendation_id}",
    response_model=DoctorRecommendationResponse,
)
def update_doctor_recommendation(
    patient_id: UUID,
    recommendation_id: UUID,
    payload: DoctorRecommendationUpdateRequest,
    context: tuple[User, Doctor] = Depends(require_approved_doctor),
    db: Session = Depends(get_db),
):
    """Update a DRAFT doctor-authored dietary recommendation. Submitted recommendations are immutable."""
    _, doctor = context
    _get_assigned_patient_or_403(doctor, patient_id, db)
    rec = _get_doctor_recommendation_or_error(doctor, patient_id, recommendation_id, db)

    if rec.status != "DRAFT":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Submitted recommendations are immutable and cannot be edited",
        )

    update_data = payload.dict(exclude_unset=True)
    new_start = update_data.get("start_date", rec.start_date)
    new_end = update_data.get("end_date", rec.end_date)
    if new_start is not None and new_end is not None and new_end < new_start:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="end_date must be on or after start_date",
        )

    for field in ("title", "summary", "dietary_objective", "start_date", "end_date", "doctor_comments"):
        if field in update_data:
            setattr(rec, field, update_data[field])

    if "meals" in update_data and payload.meals is not None:
        rec.meals.clear()
        db.flush()
        for meal_row in _build_meal_models(rec.id, payload.meals):
            db.add(meal_row)

    rec.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(rec)
    return rec


@router.post(
    "/patients/{patient_id}/recommendations/{recommendation_id}/submit",
    response_model=DoctorRecommendationResponse,
)
def submit_doctor_recommendation(
    patient_id: UUID,
    recommendation_id: UUID,
    context: tuple[User, Doctor] = Depends(require_approved_doctor),
    db: Session = Depends(get_db),
):
    """Submit a DRAFT dietary recommendation, locking it from further silent edits."""
    _, doctor = context
    _get_assigned_patient_or_403(doctor, patient_id, db)
    rec = _get_doctor_recommendation_or_error(doctor, patient_id, recommendation_id, db)

    if rec.status != "DRAFT":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Recommendation has already been submitted",
        )

    if not rec.title or not rec.title.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Recommendation title is required before submission",
        )

    if not rec.meals:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one meal entry is required before submitting a recommendation",
        )

    now = datetime.now(timezone.utc)
    rec.status = "SUBMITTED"
    rec.submitted_at = now
    rec.updated_at = now

    notification = Notification(
        user_id=rec.patient_id,
        recipient_role="patient",
        event_type="dietary_recommendation_submitted",
        title="New Dietary Recommendation",
        message="Your doctor has submitted a new dietary recommendation. Open NutriCare to view it.",
        is_read=False,
        created_at=now,
    )
    db.add(notification)

    db.commit()
    db.refresh(rec)

    try:
        send_fcm_notification_to_user(
            db,
            rec.patient_id,
            title="New Dietary Recommendation",
            body="Your doctor has submitted a new dietary recommendation. Open NutriCare to view it.",
            data={
                "event_type": "dietary_recommendation_submitted",
                "recommendation_id": str(rec.id),
            },
        )
    except Exception:
        pass

    return rec
