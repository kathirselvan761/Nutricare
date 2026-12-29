from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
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
    DietSurvey,
    Doctor,
    DoctorPatientAssignment,
    DoctorReviewDecision,
    DoctorReviewRequest,
    EducationalMealPlan,
    FoodActionSuggestion,
    FoodAnalysisRecord,
    FoodLog,
    HealthSurvey,
    PatientSession,
    User,
)
from app.routers.auth import _issue_session_for_user
from app.routers.chatbot_proxy import ChatbotProxyClient, get_chatbot_proxy_client
from app.routers.notifications import create_user_notification
from app.routers.nutrition import _assemble_integrated_profile, _persist_analysis_and_plan
from app.schemas import (
    AssignedPatientDetailResponse,
    AssignedPatientResponse,
    DietSurveyResponse,
    DoctorAuthResponse,
    DoctorLoginRequest,
    DoctorRegisterRequest,
    DoctorRegisterResponse,
    DoctorReviewDecisionCreate,
    DoctorReviewDecisionResponse,
    DoctorReviewRequestResponse,
    DoctorSummaryResponse,
    FoodActionSuggestionResponse,
    FoodAnalysisRecordResponse,
    FoodLogResponse,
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


def _serialize_review_request(
    req: DoctorReviewRequest,
    db: Session,
) -> DoctorReviewRequestResponse:
    decision = (
        db.query(DoctorReviewDecision)
        .filter(DoctorReviewDecision.review_request_id == req.id)
        .first()
    )
    resp = DoctorReviewRequestResponse.model_validate(req)
    resp.decision = DoctorReviewDecisionResponse.model_validate(decision) if decision else None
    return resp


@router.get("/patients/{patient_id}/food-analysis")
def get_assigned_patient_food_analysis(
    patient_id: UUID,
    context: tuple[User, Doctor] = Depends(require_approved_doctor),
    db: Session = Depends(get_db),
):
    """Retrieve assigned patient's food logs, analyses, and action suggestions."""
    _, doctor = context
    _get_assigned_patient_or_403(doctor, patient_id, db)

    try:
        with db.begin_nested():
            logs = (
                db.query(FoodLog)
                .filter(FoodLog.patient_id == patient_id)
                .order_by(FoodLog.created_at.desc())
                .all()
            )
    except Exception:
        logs = []

    try:
        with db.begin_nested():
            analyses = (
                db.query(FoodAnalysisRecord)
                .filter(FoodAnalysisRecord.patient_id == patient_id)
                .order_by(FoodAnalysisRecord.created_at.desc())
                .all()
            )
    except Exception:
        analyses = []

    analysis_items = []
    for rec in analyses:
        try:
            with db.begin_nested():
                actions = (
                    db.query(FoodActionSuggestion)
                    .filter(FoodActionSuggestion.analysis_id == rec.id)
                    .all()
                )
        except Exception:
            actions = []
        analysis_items.append(
            FoodAnalysisRecordResponse(
                id=rec.id,
                patient_id=rec.patient_id,
                food_log_id=rec.food_log_id,
                query_text=rec.query_text,
                detected_language=rec.detected_language,
                matched_food_id=rec.matched_food_id,
                nutrition_summary=rec.nutrition_summary or {},
                missing_information=rec.missing_information or [],
                clinical_use_allowed=bool(rec.clinical_use_allowed),
                created_at=rec.created_at,
                actions=[FoodActionSuggestionResponse.model_validate(a) for a in actions],
            )
        )
    return {
        "patient_id": str(patient_id),
        "food_logs": [FoodLogResponse.model_validate(l) for l in logs],
        "analyses": analysis_items,
    }


@router.get("/reviews", response_model=list[DoctorReviewRequestResponse])
def list_doctor_review_requests(
    context: tuple[User, Doctor] = Depends(require_approved_doctor),
    db: Session = Depends(get_db),
):
    """List review requests belonging to patients actively assigned to this doctor."""
    _, doctor = context
    assigned_patient_ids = [
        row.patient_id
        for row in db.query(DoctorPatientAssignment)
        .filter(
            DoctorPatientAssignment.doctor_id == doctor.id,
            DoctorPatientAssignment.status == "active",
        )
        .all()
    ]
    if not assigned_patient_ids:
        return []
    try:
        with db.begin_nested():
            requests = (
                db.query(DoctorReviewRequest)
                .filter(
                    DoctorReviewRequest.patient_id.in_(assigned_patient_ids),
                    (
                        (DoctorReviewRequest.assigned_doctor_id == doctor.id)
                        | (DoctorReviewRequest.assigned_doctor_id.is_(None))
                    ),
                )
                .order_by(DoctorReviewRequest.created_at.desc())
                .all()
            )
            return [_serialize_review_request(req, db) for req in requests]
    except Exception:
        return []


@router.get("/reviews/history", response_model=list[DoctorReviewRequestResponse])
def list_doctor_review_history(
    context: tuple[User, Doctor] = Depends(require_approved_doctor),
    db: Session = Depends(get_db),
):
    """List completed review decisions recorded by this approved doctor."""
    _, doctor = context
    try:
        with db.begin_nested():
            decisions = (
                db.query(DoctorReviewDecision)
                .filter(DoctorReviewDecision.doctor_id == doctor.id)
                .order_by(DoctorReviewDecision.decided_at.desc())
                .all()
            )
            req_ids = [d.review_request_id for d in decisions]
            if not req_ids:
                return []
            reqs = (
                db.query(DoctorReviewRequest)
                .filter(DoctorReviewRequest.id.in_(req_ids))
                .order_by(DoctorReviewRequest.updated_at.desc())
                .all()
            )
            return [_serialize_review_request(req, db) for req in reqs]
    except Exception:
        return []


@router.get("/reviews/{review_id}", response_model=DoctorReviewRequestResponse)
def get_doctor_review_detail(
    review_id: UUID,
    context: tuple[User, Doctor] = Depends(require_approved_doctor),
    db: Session = Depends(get_db),
):
    _, doctor = context
    req = db.query(DoctorReviewRequest).filter(DoctorReviewRequest.id == review_id).first()
    if req is None:
        raise HTTPException(status_code=404, detail="Review request not found")
    _get_assigned_patient_or_403(doctor, req.patient_id, db)
    if req.assigned_doctor_id is not None and req.assigned_doctor_id != doctor.id:
        raise HTTPException(status_code=403, detail="Review request assigned to another doctor")
    return _serialize_review_request(req, db)


@router.post("/reviews/{review_id}/decision", response_model=DoctorReviewRequestResponse)
def submit_doctor_review_decision(
    review_id: UUID,
    payload: DoctorReviewDecisionCreate,
    context: tuple[User, Doctor] = Depends(require_approved_doctor),
    db: Session = Depends(get_db),
):
    """Submit an authorized clinician decision while preserving clinical_use_allowed=False."""
    doctor_user, doctor = context
    req = db.query(DoctorReviewRequest).filter(DoctorReviewRequest.id == review_id).first()
    if req is None:
        raise HTTPException(status_code=404, detail="Review request not found")

    if req.patient_id == doctor_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Self-approval of own patient record is prohibited",
        )

    _get_assigned_patient_or_403(doctor, req.patient_id, db)

    if req.assigned_doctor_id is not None and req.assigned_doctor_id != doctor.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Review request is assigned to another clinician",
        )

    existing_decision = (
        db.query(DoctorReviewDecision)
        .filter(DoctorReviewDecision.review_request_id == req.id)
        .first()
    )
    if existing_decision is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A decision has already been recorded for this review request",
        )

    state_map = {
        "approve": "APPROVED_FOR_EDUCATIONAL_REVIEW",
        "reject": "REJECTED_BY_DOCTOR",
        "request_modification": "MODIFICATION_REQUESTED",
    }
    req.approval_state = state_map[payload.decision]
    req.assigned_doctor_id = doctor.id
    # Doctor sign-off grants educational review visibility if approved,
    # while NEVER overriding system clinical_use_allowed=False lock.
    req.patient_release_allowed = payload.decision == "approve"
    req.clinical_use_allowed = False
    req.updated_at = datetime.now(timezone.utc)

    decision_row = DoctorReviewDecision(
        review_request_id=req.id,
        doctor_id=doctor.id,
        decision=payload.decision,
        clinical_notes=payload.clinical_notes,
        requested_modifications=payload.requested_modifications,
        patient_release_allowed=payload.decision == "approve",
        clinical_use_allowed=False,
    )
    db.add(decision_row)

    if req.meal_plan_id is not None:
        plan = (
            db.query(EducationalMealPlan)
            .filter(EducationalMealPlan.id == req.meal_plan_id)
            .first()
        )
        if plan is not None:
            plan.patient_release_allowed = payload.decision == "approve"
            plan.clinical_use_allowed = False

    if req.analysis_id is not None:
        (
            db.query(FoodActionSuggestion)
            .filter(FoodActionSuggestion.analysis_id == req.analysis_id)
            .update(
                {FoodActionSuggestion.review_status: state_map[payload.decision]},
                synchronize_session=False,
            )
        )

    notif_type = (
        "REVIEW_MODIFICATION_REQUEST"
        if payload.decision == "request_modification"
        else "DOCTOR_REVIEW_DECISION"
    )
    create_user_notification(
        db,
        user_id=req.patient_id,
        notification_type=notif_type,
        title=f"Clinician Review Update: {req.approval_state.replace('_', ' ').title()}",
        message=(
            f"Dr. {doctor_user.full_name or 'Clinician'} completed review of request {str(req.id)[:8]} "
            f"({req.approval_state}): {payload.clinical_notes}"
        ),
        lock_screen_safe_summary="You have a new NutriCare clinician review status update.",
        dedup_key=f"review-decision:{req.id}",
    )

    db.commit()
    db.refresh(req)
    return _serialize_review_request(req, db)


@router.post("/patients/{patient_id}/generate-recommendation")
async def generate_patient_recommendation_for_doctor(
    patient_id: UUID,
    context: tuple[User, Doctor] = Depends(require_approved_doctor),
    db: Session = Depends(get_db),
    client: ChatbotProxyClient = Depends(get_chatbot_proxy_client),
):
    """Run food recommendation & meal plan model for an assigned patient who completed Health & Diet surveys."""
    _, doctor = context
    _, patient = _get_assigned_patient_or_403(doctor, patient_id, db)

    health = (
        db.query(HealthSurvey)
        .filter(HealthSurvey.patient_id == patient.id)
        .order_by(HealthSurvey.created_at.desc())
        .first()
    )
    diet = (
        db.query(DietSurvey)
        .filter(DietSurvey.patient_id == patient.id)
        .order_by(DietSurvey.created_at.desc())
        .first()
    )
    if health is None or diet is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Patient must complete both Health Survey and Diet Survey before running food recommendations",
        )

    profile_payload = _assemble_integrated_profile(
        patient,
        db,
        language="english",
        allow_synthetic_fallback=False,
    )

    existing_logs = (
        db.query(FoodLog)
        .filter(FoodLog.patient_id == patient.id)
        .order_by(FoodLog.created_at.desc())
        .limit(25)
        .all()
    )
    primary_log_id = existing_logs[0].id if existing_logs else None
    if existing_logs:
        food_logs_payload = [
            {
                "meal_date": log_row.meal_date,
                "meal_type": log_row.meal_type,
                "food_name": log_row.food_name,
                "quantity": log_row.quantity,
                "quantity_unit": log_row.quantity_unit,
                "preparation_method": log_row.preparation_method,
            }
            for log_row in existing_logs
        ]
    else:
        today_str = datetime.now(timezone.utc).date().isoformat()
        food_logs_payload = [
            {
                "meal_date": today_str,
                "meal_type": "breakfast",
                "food_name": "Idli",
                "quantity": 2.0,
                "quantity_unit": "pieces",
                "preparation_method": "steamed",
            }
        ]

    upstream = await client.integrated_complete(
        str(patient.id),
        {
            "profile": profile_payload,
            "food_logs": food_logs_payload,
            "query": "Generate personalized food recommendations and daily diet plan for clinician review.",
        },
    )

    persisted = _persist_analysis_and_plan(
        patient=patient,
        db=db,
        query_text="Doctor-initiated food recommendation and daily meal plan",
        primary_food_log_id=primary_log_id,
        upstream=upstream,
        plan_scope="daily",
        submit_for_review=True,
    )
    review_req = persisted["review_request"]
    if review_req is not None:
        review_req.assigned_doctor_id = doctor.id

    db.commit()
    if review_req is not None:
        db.refresh(review_req)

    return {
        "analysis_id": str(persisted["analysis_record"].id),
        "meal_plan_id": str(persisted["plan_row"].id),
        "review_request_id": str(review_req.id) if review_req else None,
        "action_count": len(persisted["action_rows"]),
        "meal_item_count": len(persisted["plan_items"]),
        "approval_state": review_req.approval_state if review_req else "PENDING_DOCTOR_REVIEW",
    }
