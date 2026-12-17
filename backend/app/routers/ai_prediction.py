import time
from typing import Any, Callable
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app import config
from app.database import get_db
from app.dependencies import get_current_patient
from app.models import (
    AiPrediction,
    DietSurvey,
    Doctor,
    DoctorPatientAssignment,
    HealthSurvey,
    User,
)
from app.schemas import (
    FoodCatalogResponse,
    FoodPredictionHistoryItem,
    FoodPredictionHistoryResponse,
    FoodPredictionResult,
    ResearchPredictionRequest,
    ResearchPredictionResponse,
    SyntheticFoodPredictionRequest,
    SyntheticFoodPredictionResponse,
)
from app.services.ai_service import fetch_ai_safety
from app.services.food_research_predictor import (
    SYNTHETIC_FOOD_SAFETY_NOTICE,
    FoodResearchModelError,
    build_synthetic_food_features,
    get_synthetic_food_catalog,
    run_synthetic_food_model,
)
from app.services.feature_engineering import (
    FeatureValidationError,
    build_all_features,
    build_compliance_features,
    build_food_features,
    build_health_features,
    validate_synthetic_features,
)
from app.services.ml_client import MLClient, MLClientError

router = APIRouter(
    prefix="/api/ai/research",
    tags=["AI Research Predictions"],
)


def _resolve_target_patient_id(
    current_user: User,
    requested_patient_id: UUID | None,
    db: Session,
) -> UUID:
    if current_user.role == "patient":
        if requested_patient_id is not None and requested_patient_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to run predictions for another patient",
            )
        return current_user.id

    if current_user.role == "doctor":
        if requested_patient_id is None:
            raise HTTPException(
                status_code=422,
                detail="patient_id is required for doctor-initiated research predictions",
            )
        doctor = db.query(Doctor).filter(Doctor.user_id == current_user.id).first()
        if not doctor or doctor.verification_status != "approved":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Approved doctor privileges required",
            )
        assignment = (
            db.query(DoctorPatientAssignment)
            .filter(
                DoctorPatientAssignment.doctor_id == doctor.id,
                DoctorPatientAssignment.patient_id == requested_patient_id,
                DoctorPatientAssignment.status == "active",
            )
            .first()
        )
        if not assignment:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patient is not assigned to this doctor",
            )
        return requested_patient_id

    if current_user.role == "admin":
        if requested_patient_id is None:
            raise HTTPException(
                status_code=422,
                detail="patient_id is required",
            )
        return requested_patient_id

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Role is not authorized for research predictions",
    )


async def _enforce_research_safety() -> dict[str, Any]:
    if not config.ML_RESEARCH_INFERENCE_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Research inference is disabled in backend configuration (ML_RESEARCH_INFERENCE_ENABLED=false)",
        )

    safety = await fetch_ai_safety(use_cache=False)
    if not safety.get("available"):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ML server safety endpoint is unavailable; inference blocked",
        )

    if not safety.get("research_predictions_enabled", False):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Research inference is disabled by ML server safety policy",
        )

    return safety


_FOOD_LABEL_MAP: dict[int, str] = {
    0: "not_ordered",
    1: "ordered",
}


def _parse_food_prediction_result(prediction_result: dict[str, Any]) -> FoodPredictionResult | None:
    pred = prediction_result.get("prediction")
    if isinstance(pred, bool) or pred not in (0, 1):
        return None
    raw_probs = prediction_result.get("class_probabilities")
    probs: dict[str, float] | None = None
    order_prob: float | None = None
    if isinstance(raw_probs, dict):
        probs = {str(k): float(v) for k, v in raw_probs.items() if isinstance(v, (int, float))}
        if "1" in probs:
            order_prob = probs["1"]
    return FoodPredictionResult(
        prediction=int(pred),
        predicted_label=_FOOD_LABEL_MAP[int(pred)],
        order_probability=order_prob,
        class_probabilities=probs,
        interpretation=str(
            prediction_result.get(
                "interpretation",
                "Synthetic food ordering prediction. Not nutritional suitability.",
            )
        ),
        clinical_use_allowed=False,
        patient_consumption_allowed=False,
    )


def _extract_snapshot_text(snapshot: Any, key: str) -> str | None:
    if not isinstance(snapshot, dict):
        return None
    value = snapshot.get(key)
    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned if cleaned else None
    return None


def build_food_prediction_history_item(row: AiPrediction) -> FoodPredictionHistoryItem:
    raw_result = row.prediction_result if isinstance(row.prediction_result, dict) else {}
    parsed = _parse_food_prediction_result(raw_result)
    return FoodPredictionHistoryItem(
        prediction_id=row.id,
        model_name=row.model_name,
        prediction_status=row.prediction_status,
        dish_name=_extract_snapshot_text(row.input_snapshot, "dish_name"),
        cuisine_type=_extract_snapshot_text(row.input_snapshot, "cuisine_type"),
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


async def _run_research_prediction(
    model_name: str,
    feature_builder: Callable[[HealthSurvey | None, DietSurvey | None], dict[str, Any]],
    ml_invoker: Callable[[MLClient, dict[str, Any]], Any],
    payload: ResearchPredictionRequest,
    current_user: User,
    db: Session,
) -> ResearchPredictionResponse:
    target_patient_id = _resolve_target_patient_id(current_user, payload.patient_id, db)
    safety = await _enforce_research_safety()

    if not payload.synthetic_data:
        raise HTTPException(
            status_code=422,
            detail="Real patient data inference is not permitted; external ML server requires synthetic_data=true",
        )

    if payload.override_features is not None:
        if not payload.override_features:
            raise HTTPException(
                status_code=422,
                detail="override_features cannot be empty",
            )
        try:
            features = validate_synthetic_features(model_name, payload.override_features)
        except FeatureValidationError as exc:
            raise HTTPException(
                status_code=422,
                detail=exc.detail,
            )
    else:
        health_survey = (
            db.query(HealthSurvey)
            .filter(HealthSurvey.patient_id == target_patient_id)
            .order_by(HealthSurvey.created_at.desc())
            .first()
        )
        diet_survey = (
            db.query(DietSurvey)
            .filter(DietSurvey.patient_id == target_patient_id)
            .order_by(DietSurvey.created_at.desc())
            .first()
        )
        try:
            feature_builder(health_survey, diet_survey)
        except FeatureValidationError as exc:
            raise HTTPException(
                status_code=422,
                detail=exc.detail,
            )
        raise HTTPException(
            status_code=422,
            detail=(
                "Real patient survey data cannot be forwarded to an inference endpoint "
                "requiring synthetic_data=true; supply synthetic override_features instead"
            ),
        )

    client = MLClient()
    started = time.perf_counter()
    try:
        prediction_result = await ml_invoker(client, features)
    except MLClientError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    elapsed = round(time.perf_counter() - started, 4)

    record = AiPrediction(
        patient_id=target_patient_id,
        model_name=model_name,
        model_version=str(prediction_result.get("model_version")) if prediction_result.get("model_version") else None,
        input_snapshot=features,
        prediction_result=prediction_result,
        prediction_status="success",
        execution_time=elapsed,
    )
    db.add(record)
    db.commit()

    parsed_food = (
        _parse_food_prediction_result(prediction_result)
        if model_name == "food_recommendation"
        else None
    )

    return ResearchPredictionResponse(
        patient_id=target_patient_id,
        model_name=model_name,
        research_only=True,
        prediction_status="success",
        execution_time=elapsed,
        prediction_result=prediction_result,
        parsed_food_result=parsed_food,
        safety_notice=str(
            safety.get(
                "message",
                "RESEARCH_ONLY: Do not use predictions to prescribe diets or medical treatment.",
            )
        ),
    )


@router.get("/predictions", response_model=FoodPredictionHistoryResponse)
def get_food_prediction_history(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    if current_user.role != "patient":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only patients can access their own prediction history",
        )

    base_query = db.query(AiPrediction).filter(
        AiPrediction.patient_id == current_user.id,
        AiPrediction.model_name == "food_recommendation",
    )
    total = base_query.count()
    rows = (
        base_query.order_by(AiPrediction.created_at.desc(), AiPrediction.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    items = [build_food_prediction_history_item(row) for row in rows]

    return FoodPredictionHistoryResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
        has_more=(offset + len(items)) < total,
        research_only=True,
    )


@router.post("/predict/food", response_model=ResearchPredictionResponse)
async def predict_food_research(
    payload: ResearchPredictionRequest,
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    return await _run_research_prediction(
        model_name="food_recommendation",
        feature_builder=build_food_features,
        ml_invoker=lambda c, f: c.predict_food(f),
        payload=payload,
        current_user=current_user,
        db=db,
    )


@router.get("/food-catalog", response_model=FoodCatalogResponse)
def get_synthetic_food_research_catalog(
    current_user: User = Depends(get_current_patient),
):
    """Return verified candidate dishes, cuisines, and synthetic research profiles."""
    if current_user.role not in ("patient", "doctor", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Role is not authorized to view AI research catalog",
        )
    catalog = get_synthetic_food_catalog()
    return FoodCatalogResponse(
        dish_names=catalog["dish_names"],
        cuisine_types=catalog["cuisine_types"],
        synthetic_profiles=catalog["synthetic_profiles"],
        research_only=True,
    )


@router.post("/food-prediction", response_model=SyntheticFoodPredictionResponse)
def create_synthetic_food_research_prediction(
    payload: SyntheticFoodPredictionRequest,
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    """Execute the trained Food Recommendation model strictly on synthetic research inputs."""
    if not config.ML_SYNTHETIC_FOOD_RESEARCH_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Synthetic food research predictor is disabled in backend configuration.",
        )

    if not payload.synthetic_data:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Real patient predictions are disabled. Only synthetic_data=true is permitted.",
        )

    target_patient_id = _resolve_target_patient_id(current_user, payload.patient_id, db)
    patient = (
        db.query(User)
        .filter(User.id == target_patient_id, User.role == "patient")
        .first()
    )
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target patient not found",
        )

    try:
        features = build_synthetic_food_features(
            dish_name=payload.dish_name,
            cuisine_type=payload.cuisine_type,
            synthetic_profile_id=payload.synthetic_profile_id,
            feature_overrides=payload.feature_overrides,
        )
    except FeatureValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.detail)

    started_at = time.perf_counter()
    try:
        result_payload = run_synthetic_food_model(features)
    except FoodResearchModelError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    elapsed = round(time.perf_counter() - started_at, 4)

    record = AiPrediction(
        patient_id=target_patient_id,
        model_name="food_recommendation",
        model_version=str(result_payload.get("model_version", "optimized_lightgbm")),
        input_snapshot=features,
        prediction_result=result_payload,
        prediction_status="success",
        execution_time=elapsed,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    probs = result_payload["class_probabilities"]
    predicted_class = int(result_payload["prediction"])

    return SyntheticFoodPredictionResponse(
        prediction_id=record.id,
        patient_id=target_patient_id,
        model_name="food_recommendation",
        model_version=record.model_version or "optimized_lightgbm",
        dish_name=features["dish_name"],
        cuisine_type=features["cuisine_type"],
        predicted_class=predicted_class,
        predicted_label=str(result_payload["predicted_label"]),
        class_probabilities=probs,
        prediction_probability=float(probs["1"]),
        interpretation=str(result_payload["interpretation"]),
        synthetic_data=True,
        research_only=True,
        clinical_use_allowed=False,
        patient_consumption_allowed=False,
        prediction_status="success",
        execution_time=elapsed,
        created_at=record.created_at,
        safety_notice=SYNTHETIC_FOOD_SAFETY_NOTICE,
    )


@router.post("/predict/compliance", response_model=ResearchPredictionResponse)
async def predict_compliance_research(
    payload: ResearchPredictionRequest,
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    return await _run_research_prediction(
        model_name="dietary_compliance",
        feature_builder=build_compliance_features,
        ml_invoker=lambda c, f: c.predict_compliance(f),
        payload=payload,
        current_user=current_user,
        db=db,
    )


@router.get("/food-catalog", response_model=FoodCatalogResponse)
def get_synthetic_food_research_catalog(
    current_user: User = Depends(get_current_patient),
):
    """Return verified candidate dishes, cuisines, and synthetic research profiles."""
    if current_user.role not in ("patient", "doctor", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Role is not authorized to view AI research catalog",
        )
    catalog = get_synthetic_food_catalog()
    return FoodCatalogResponse(
        dish_names=catalog["dish_names"],
        cuisine_types=catalog["cuisine_types"],
        synthetic_profiles=catalog["synthetic_profiles"],
        research_only=True,
    )


@router.post("/food-prediction", response_model=SyntheticFoodPredictionResponse)
def create_synthetic_food_research_prediction(
    payload: SyntheticFoodPredictionRequest,
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    """Execute the trained Food Recommendation model strictly on synthetic research inputs."""
    if not config.ML_SYNTHETIC_FOOD_RESEARCH_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Synthetic food research predictor is disabled in backend configuration.",
        )

    if not payload.synthetic_data:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Real patient predictions are disabled. Only synthetic_data=true is permitted.",
        )

    target_patient_id = _resolve_target_patient_id(current_user, payload.patient_id, db)
    patient = (
        db.query(User)
        .filter(User.id == target_patient_id, User.role == "patient")
        .first()
    )
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target patient not found",
        )

    try:
        features = build_synthetic_food_features(
            dish_name=payload.dish_name,
            cuisine_type=payload.cuisine_type,
            synthetic_profile_id=payload.synthetic_profile_id,
            feature_overrides=payload.feature_overrides,
        )
    except FeatureValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.detail)

    started_at = time.perf_counter()
    try:
        result_payload = run_synthetic_food_model(features)
    except FoodResearchModelError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    elapsed = round(time.perf_counter() - started_at, 4)

    record = AiPrediction(
        patient_id=target_patient_id,
        model_name="food_recommendation",
        model_version=str(result_payload.get("model_version", "optimized_lightgbm")),
        input_snapshot=features,
        prediction_result=result_payload,
        prediction_status="success",
        execution_time=elapsed,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    probs = result_payload["class_probabilities"]
    predicted_class = int(result_payload["prediction"])

    return SyntheticFoodPredictionResponse(
        prediction_id=record.id,
        patient_id=target_patient_id,
        model_name="food_recommendation",
        model_version=record.model_version or "optimized_lightgbm",
        dish_name=features["dish_name"],
        cuisine_type=features["cuisine_type"],
        predicted_class=predicted_class,
        predicted_label=str(result_payload["predicted_label"]),
        class_probabilities=probs,
        prediction_probability=float(probs["1"]),
        interpretation=str(result_payload["interpretation"]),
        synthetic_data=True,
        research_only=True,
        clinical_use_allowed=False,
        patient_consumption_allowed=False,
        prediction_status="success",
        execution_time=elapsed,
        created_at=record.created_at,
        safety_notice=SYNTHETIC_FOOD_SAFETY_NOTICE,
    )


@router.post("/predict/health", response_model=ResearchPredictionResponse)
async def predict_health_research(
    payload: ResearchPredictionRequest,
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    return await _run_research_prediction(
        model_name="health_trend",
        feature_builder=build_health_features,
        ml_invoker=lambda c, f: c.predict_health(f),
        payload=payload,
        current_user=current_user,
        db=db,
    )


@router.get("/food-catalog", response_model=FoodCatalogResponse)
def get_synthetic_food_research_catalog(
    current_user: User = Depends(get_current_patient),
):
    """Return verified candidate dishes, cuisines, and synthetic research profiles."""
    if current_user.role not in ("patient", "doctor", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Role is not authorized to view AI research catalog",
        )
    catalog = get_synthetic_food_catalog()
    return FoodCatalogResponse(
        dish_names=catalog["dish_names"],
        cuisine_types=catalog["cuisine_types"],
        synthetic_profiles=catalog["synthetic_profiles"],
        research_only=True,
    )


@router.post("/food-prediction", response_model=SyntheticFoodPredictionResponse)
def create_synthetic_food_research_prediction(
    payload: SyntheticFoodPredictionRequest,
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    """Execute the trained Food Recommendation model strictly on synthetic research inputs."""
    if not config.ML_SYNTHETIC_FOOD_RESEARCH_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Synthetic food research predictor is disabled in backend configuration.",
        )

    if not payload.synthetic_data:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Real patient predictions are disabled. Only synthetic_data=true is permitted.",
        )

    target_patient_id = _resolve_target_patient_id(current_user, payload.patient_id, db)
    patient = (
        db.query(User)
        .filter(User.id == target_patient_id, User.role == "patient")
        .first()
    )
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target patient not found",
        )

    try:
        features = build_synthetic_food_features(
            dish_name=payload.dish_name,
            cuisine_type=payload.cuisine_type,
            synthetic_profile_id=payload.synthetic_profile_id,
            feature_overrides=payload.feature_overrides,
        )
    except FeatureValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.detail)

    started_at = time.perf_counter()
    try:
        result_payload = run_synthetic_food_model(features)
    except FoodResearchModelError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    elapsed = round(time.perf_counter() - started_at, 4)

    record = AiPrediction(
        patient_id=target_patient_id,
        model_name="food_recommendation",
        model_version=str(result_payload.get("model_version", "optimized_lightgbm")),
        input_snapshot=features,
        prediction_result=result_payload,
        prediction_status="success",
        execution_time=elapsed,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    probs = result_payload["class_probabilities"]
    predicted_class = int(result_payload["prediction"])

    return SyntheticFoodPredictionResponse(
        prediction_id=record.id,
        patient_id=target_patient_id,
        model_name="food_recommendation",
        model_version=record.model_version or "optimized_lightgbm",
        dish_name=features["dish_name"],
        cuisine_type=features["cuisine_type"],
        predicted_class=predicted_class,
        predicted_label=str(result_payload["predicted_label"]),
        class_probabilities=probs,
        prediction_probability=float(probs["1"]),
        interpretation=str(result_payload["interpretation"]),
        synthetic_data=True,
        research_only=True,
        clinical_use_allowed=False,
        patient_consumption_allowed=False,
        prediction_status="success",
        execution_time=elapsed,
        created_at=record.created_at,
        safety_notice=SYNTHETIC_FOOD_SAFETY_NOTICE,
    )


@router.post("/predict/all", response_model=ResearchPredictionResponse)
async def predict_all_research(
    payload: ResearchPredictionRequest,
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    return await _run_research_prediction(
        model_name="combined_all",
        feature_builder=build_all_features,
        ml_invoker=lambda c, f: c.predict_all(
            food=f["food"],
            compliance=f["compliance"],
            health=f["health"],
            synthetic_data=True,
        ),
        payload=payload,
        current_user=current_user,
        db=db,
    )


@router.get("/food-catalog", response_model=FoodCatalogResponse)
def get_synthetic_food_research_catalog(
    current_user: User = Depends(get_current_patient),
):
    """Return verified candidate dishes, cuisines, and synthetic research profiles."""
    if current_user.role not in ("patient", "doctor", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Role is not authorized to view AI research catalog",
        )
    catalog = get_synthetic_food_catalog()
    return FoodCatalogResponse(
        dish_names=catalog["dish_names"],
        cuisine_types=catalog["cuisine_types"],
        synthetic_profiles=catalog["synthetic_profiles"],
        research_only=True,
    )


@router.post("/food-prediction", response_model=SyntheticFoodPredictionResponse)
def create_synthetic_food_research_prediction(
    payload: SyntheticFoodPredictionRequest,
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    """Execute the trained Food Recommendation model strictly on synthetic research inputs."""
    if not config.ML_SYNTHETIC_FOOD_RESEARCH_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Synthetic food research predictor is disabled in backend configuration.",
        )

    if not payload.synthetic_data:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Real patient predictions are disabled. Only synthetic_data=true is permitted.",
        )

    target_patient_id = _resolve_target_patient_id(current_user, payload.patient_id, db)
    patient = (
        db.query(User)
        .filter(User.id == target_patient_id, User.role == "patient")
        .first()
    )
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target patient not found",
        )

    try:
        features = build_synthetic_food_features(
            dish_name=payload.dish_name,
            cuisine_type=payload.cuisine_type,
            synthetic_profile_id=payload.synthetic_profile_id,
            feature_overrides=payload.feature_overrides,
        )
    except FeatureValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.detail)

    started_at = time.perf_counter()
    try:
        result_payload = run_synthetic_food_model(features)
    except FoodResearchModelError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    elapsed = round(time.perf_counter() - started_at, 4)

    record = AiPrediction(
        patient_id=target_patient_id,
        model_name="food_recommendation",
        model_version=str(result_payload.get("model_version", "optimized_lightgbm")),
        input_snapshot=features,
        prediction_result=result_payload,
        prediction_status="success",
        execution_time=elapsed,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    probs = result_payload["class_probabilities"]
    predicted_class = int(result_payload["prediction"])

    return SyntheticFoodPredictionResponse(
        prediction_id=record.id,
        patient_id=target_patient_id,
        model_name="food_recommendation",
        model_version=record.model_version or "optimized_lightgbm",
        dish_name=features["dish_name"],
        cuisine_type=features["cuisine_type"],
        predicted_class=predicted_class,
        predicted_label=str(result_payload["predicted_label"]),
        class_probabilities=probs,
        prediction_probability=float(probs["1"]),
        interpretation=str(result_payload["interpretation"]),
        synthetic_data=True,
        research_only=True,
        clinical_use_allowed=False,
        patient_consumption_allowed=False,
        prediction_status="success",
        execution_time=elapsed,
        created_at=record.created_at,
        safety_notice=SYNTHETIC_FOOD_SAFETY_NOTICE,
    )
