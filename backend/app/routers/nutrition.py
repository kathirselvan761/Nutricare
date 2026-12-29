from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_patient
from app.models import (
    DietaryMonitoringLog,
    DietSurvey,
    DoctorPatientAssignment,
    DoctorReviewDecision,
    DoctorReviewRequest,
    EducationalMealPlan,
    FoodActionSuggestion,
    FoodAnalysisRecord,
    FoodLog,
    HealthSurvey,
    MealPlanItem,
    User,
)
from app.routers.chatbot_proxy import ChatbotProxyClient, get_chatbot_proxy_client
from app.routers.ml_proxy import MLProxyClient, get_ml_proxy_client
from app.routers.notifications import create_user_notification
from app.schemas import (
    DietaryMonitoringCreate,
    DietaryMonitoringResponse,
    DoctorReviewDecisionResponse,
    DoctorReviewRequestCreate,
    DoctorReviewRequestResponse,
    EducationalMealPlanResponse,
    ExplainDiseaseRequest,
    ExplainFoodRequest,
    FoodActionSuggestionResponse,
    FoodAlternativesRequest,
    FoodAnalysisRecordResponse,
    FoodLogCreate,
    FoodLogResponse,
    GenerateMealPlanRequest,
    IntegratedFoodAnalysisRequest,
    MealPlanItemResponse,
)

router = APIRouter(
    prefix="/api",
    tags=["Nutrition, Meal Planning & Monitoring"],
)


def _assemble_integrated_profile(
    patient: User,
    db: Session,
    *,
    language: str,
    allow_synthetic_fallback: bool,
) -> dict:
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
    if health is None and not allow_synthetic_fallback:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Health survey must be completed before integrated food analysis",
        )

    age = float(health.age) if health and health.age else 42.0
    height_cm = float(health.height_cm) if health and health.height_cm else 168.0
    weight_kg = float(health.weight_kg) if health and health.weight_kg else 72.0
    conditions = (
        list(health.diagnosed_conditions)
        if health and health.diagnosed_conditions
        else ["type2_diabetes"]
    )
    meds = list(health.medications) if health and health.medications else []
    allergies = list(diet.allergies) if diet and diet.allergies else []
    restrictions = (
        list(diet.dietary_restrictions) if diet and diet.dietary_restrictions else []
    )
    diet_prefs = (
        [diet.food_preference] if diet and diet.food_preference else ["vegetarian"]
    )

    return {
        "patient_identifier": str(patient.id),
        "age": age,
        "gender_or_sex": health.gender if health else "unspecified",
        "height_cm": height_cm,
        "weight_kg": weight_kg,
        "waist_cm": float(health.waist_cm) if health and health.waist_cm else None,
        "diagnosed_conditions": conditions,
        "disease_severity_or_stage": None,
        "laboratory_values": None,
        "current_medications": meds,
        "allergies": allergies,
        "food_intolerances": [],
        "dietary_preferences": diet_prefs + restrictions,
        "activity_level": health.activity_level if health else "moderate",
        "cuisine_preference": ["South Indian"],
        "season": "summer",
        "language": language,
    }


def _persist_analysis_and_plan(
    *,
    patient: User,
    db: Session,
    query_text: str,
    primary_food_log_id: UUID | None,
    upstream: dict,
    plan_scope: str,
    submit_for_review: bool,
) -> dict:
    current_food_analysis = upstream.get("current_food_analysis", {})
    food_actions_block = upstream.get("food_actions", {})
    analysed_foods = current_food_analysis.get("analysed_foods") or []
    first_matched_id = next(
        (str(item.get("food_id")) for item in analysed_foods if item.get("food_id")),
        None,
    )

    analysis_record = FoodAnalysisRecord(
        patient_id=patient.id,
        food_log_id=primary_food_log_id,
        query_text=query_text,
        detected_language=str(upstream.get("detected_language", "english")),
        matched_food_id=first_matched_id,
        nutrition_summary=current_food_analysis,
        missing_information=current_food_analysis.get("missing_information") or [],
        clinical_use_allowed=False,
    )
    db.add(analysis_record)
    db.flush()

    action_rows: list[FoodActionSuggestion] = []
    seen_action_foods: set[str] = set()
    for item in food_actions_block.get("evaluated_foods") or []:
        fname = str(item.get("food_name", "Unknown"))
        seen_action_foods.add(fname.strip().casefold())
        row = FoodActionSuggestion(
            analysis_id=analysis_record.id,
            patient_id=patient.id,
            food_name=fname,
            recommended_action=str(item.get("recommended_action", "BLOCK_OR_AVOID")),
            review_status=str(item.get("review_status", "REVIEW_REQUIRED")),
            reason=item.get("reason"),
            warnings=item.get("warnings") or [],
            modifications=item.get("modifications") or [],
            alternatives=item.get("alternatives") or [],
            evidence_status=str(item.get("evidence_status", "SYNTHETIC_TEST_RULE")),
            clinical_use_allowed=False,
        )
        db.add(row)
        action_rows.append(row)

    rec_output = upstream.get("recommendation_engine_output") or {}
    for rec_item in rec_output.get("recommendations") or []:
        if not isinstance(rec_item, dict):
            continue
        rfname = str(rec_item.get("food_name") or rec_item.get("name") or "").strip()
        if not rfname or rfname.casefold() in seen_action_foods:
            continue
        seen_action_foods.add(rfname.casefold())
        row = FoodActionSuggestion(
            analysis_id=analysis_record.id,
            patient_id=patient.id,
            food_name=rfname,
            recommended_action="RETAIN_CANDIDATE",
            review_status="PENDING_CLINICAL_REVIEW",
            reason=rec_item.get("reason") or rec_item.get("suitability_reason") or "Model-recommended food for patient profile.",
            warnings=rec_item.get("warnings") or [],
            modifications=rec_item.get("modifications") or [],
            alternatives=rec_item.get("alternatives") or [],
            evidence_status="RECOMMENDATION_ENGINE",
            clinical_use_allowed=False,
        )
        db.add(row)
        action_rows.append(row)
    db.flush()

    plan_block = (
        upstream.get("weekly_meal_plan")
        if plan_scope == "weekly"
        else upstream.get("daily_meal_plan")
    ) or {}
    chatbot_suggestions = upstream.get("chatbot_educational_meal_suggestions") or {}
    effective_plan_payload = (
        plan_block
        if plan_block.get("days") or plan_block.get("meals") or plan_block.get("meal_slots")
        else chatbot_suggestions
    )
    plan_status = str(
        plan_block.get("status")
        if plan_block.get("days") or plan_block.get("meals")
        else ("READY_FOR_CLINICIAN_REVIEW" if chatbot_suggestions.get("meal_slots") else chatbot_suggestions.get("status", "INSUFFICIENT_EVIDENCE"))
    )
    plan_row = EducationalMealPlan(
        patient_id=patient.id,
        plan_scope=plan_scope,
        status=plan_status,
        language=str(upstream.get("response_language", "english")),
        source_mode="PROVISIONAL_EDUCATIONAL_REFERENCE" if effective_plan_payload is chatbot_suggestions else "RECOMMENDATION_ENGINE",
        safety_warnings=(plan_block.get("blocked_reasons") or chatbot_suggestions.get("safety_notes") or []),
        plan_payload=effective_plan_payload,
        disclaimer=str(
            upstream.get(
                "disclaimer",
                "Educational and research preview only; doctor review required before clinical use.",
            )
        ),
        clinical_use_allowed=False,
        patient_release_allowed=False,
    )
    db.add(plan_row)
    db.flush()

    saved_items: list[MealPlanItem] = []
    seen_slots: set[tuple[int, str, str]] = set()

    meal_slots_list = effective_plan_payload.get("meal_slots") or []
    if isinstance(meal_slots_list, list):
        for entry in meal_slots_list:
            if not isinstance(entry, dict):
                continue
            slot = str(entry.get("slot") or "meal")
            sf = entry.get("suggested_food") if isinstance(entry.get("suggested_food"), dict) else {}
            fname = sf.get("english_name") or sf.get("name") or sf.get("food_name") or entry.get("food_name")
            if not fname:
                continue
            key = (1, slot, str(fname))
            if key in seen_slots:
                continue
            seen_slots.add(key)
            raw_portion = str(entry.get("portion_and_preparation_tip") or sf.get("healthy_preparation_note") or "1 serving")
            m_item = MealPlanItem(
                meal_plan_id=plan_row.id,
                day_number=1,
                meal_slot=slot,
                food_name=str(fname)[:256],
                food_id=str(sf.get("food_id") or entry.get("food_id"))[:128] if (sf.get("food_id") or entry.get("food_id")) else None,
                portion_description=raw_portion[:125],
                notes=str(entry.get("portion_and_preparation_tip") or sf.get("healthy_preparation_note") or ""),
                allergen_safety_status="SAFE_VERIFIED" if not sf.get("allergens") else "CHECK_ALLERGENS",
            )
            db.add(m_item)
            saved_items.append(m_item)
            if str(fname).strip().casefold() not in seen_action_foods:
                seen_action_foods.add(str(fname).strip().casefold())
                act_row = FoodActionSuggestion(
                    analysis_id=analysis_record.id,
                    patient_id=patient.id,
                    food_name=str(fname),
                    recommended_action="RETAIN_CANDIDATE",
                    review_status="PENDING_CLINICAL_REVIEW",
                    reason=str(entry.get("portion_and_preparation_tip") or sf.get("healthy_preparation_note") or "Recommended meal slot food."),
                    warnings=[],
                    modifications=[],
                    alternatives=[{"food_name": alt} for alt in (entry.get("safe_alternatives") or sf.get("healthy_alternatives") or [])],
                    evidence_status="RECOMMENDATION_ENGINE",
                    clinical_use_allowed=False,
                )
                db.add(act_row)
                action_rows.append(act_row)

    meals_raw = effective_plan_payload.get("meals") or {}
    if isinstance(meals_raw, dict):
        for slot, items in meals_raw.items():
            entry_list = items if isinstance(items, list) else [items]
            for entry in entry_list:
                fname = (
                    entry.get("english_name") or entry.get("food_name") or entry.get("name")
                    if isinstance(entry, dict)
                    else str(entry)
                )
                if not fname:
                    continue
                key = (1, str(slot), str(fname))
                if key in seen_slots:
                    continue
                seen_slots.add(key)
                m_item = MealPlanItem(
                    meal_plan_id=plan_row.id,
                    day_number=1,
                    meal_slot=str(slot),
                    food_name=str(fname),
                    food_id=str(entry.get("food_id")) if isinstance(entry, dict) and entry.get("food_id") else None,
                    portion_description=str(entry.get("portion", "1 serving")) if isinstance(entry, dict) else "1 serving",
                    notes=str(entry.get("note", "")) if isinstance(entry, dict) else None,
                    allergen_safety_status=str(entry.get("allergen_status", "NOT_ESTABLISHED")) if isinstance(entry, dict) else "NOT_ESTABLISHED",
                )
                db.add(m_item)
                saved_items.append(m_item)
    elif isinstance(meals_raw, list):
        for entry in meals_raw:
            if not isinstance(entry, dict):
                continue
            slot = str(entry.get("slot") or entry.get("meal_slot") or entry.get("meal_type") or "meal")
            fname = entry.get("english_name") or entry.get("food_name") or entry.get("name")
            if not fname:
                continue
            key = (1, slot, str(fname))
            if key in seen_slots:
                continue
            seen_slots.add(key)
            m_item = MealPlanItem(
                meal_plan_id=plan_row.id,
                day_number=1,
                meal_slot=slot,
                food_name=str(fname),
                food_id=str(entry.get("food_id")) if entry.get("food_id") else None,
                portion_description=str(entry.get("portion") or entry.get("portion_description") or "1 serving"),
                notes=str(entry.get("note") or entry.get("notes") or ""),
                allergen_safety_status=str(entry.get("allergen_status", "NOT_ESTABLISHED")),
            )
            db.add(m_item)
            saved_items.append(m_item)

    days_list = effective_plan_payload.get("days") or []
    if isinstance(days_list, list):
        for idx, day_obj in enumerate(days_list, start=1):
            if not isinstance(day_obj, dict):
                continue
            day_meals = day_obj.get("meals") or {}
            if isinstance(day_meals, dict):
                for slot, entry in day_meals.items():
                    fname = entry.get("food_name") if isinstance(entry, dict) else str(entry)
                    if not fname:
                        continue
                    key = (idx, str(slot), str(fname))
                    if key in seen_slots:
                        continue
                    seen_slots.add(key)
                    m_item = MealPlanItem(
                        meal_plan_id=plan_row.id,
                        day_number=idx,
                        meal_slot=str(slot),
                        food_name=str(fname),
                        food_id=str(entry.get("food_id")) if isinstance(entry, dict) and entry.get("food_id") else None,
                        portion_description="1 serving",
                        allergen_safety_status="NOT_ESTABLISHED",
                    )
                    db.add(m_item)
                    saved_items.append(m_item)
    db.flush()

    review_req: DoctorReviewRequest | None = None
    if submit_for_review:
        assignment = (
            db.query(DoctorPatientAssignment)
            .filter(
                DoctorPatientAssignment.patient_id == patient.id,
                DoctorPatientAssignment.status == "active",
            )
            .order_by(DoctorPatientAssignment.assigned_at.desc())
            .first()
        )
        review_contract = upstream.get("doctor_review_contract") or {}
        review_req = DoctorReviewRequest(
            patient_id=patient.id,
            assigned_doctor_id=assignment.doctor_id if assignment else None,
            analysis_id=analysis_record.id,
            meal_plan_id=plan_row.id,
            approval_state="PENDING_DOCTOR_REVIEW",
            patient_release_allowed=False,
            clinical_use_allowed=False,
            pending_action_count=int(review_contract.get("pending_action_count", len(action_rows))),
            blocked_food_count=int(review_contract.get("blocked_food_count", 0)),
            checklist=review_contract.get("review_checklist") or [],
            missing_information=review_contract.get("missing_information") or [],
        )
        db.add(review_req)
        db.flush()

    monitoring_contract = upstream.get("monitoring_notification_contract") or {}
    if monitoring_contract:
        create_user_notification(
            db,
            user_id=patient.id,
            notification_type="DIETARY_MONITORING_SUMMARY",
            title=str(monitoring_contract.get("title", "NutriCare AI: Dietary Analysis Logged")),
            message=str(monitoring_contract.get("message", "Food analysis completed and queued for clinician review.")),
            lock_screen_safe_summary="Your NutriCare nutrition update is ready.",
            dedup_key=f"analysis:{analysis_record.id}",
        )

    return {
        "analysis_record": analysis_record,
        "action_rows": action_rows,
        "plan_row": plan_row,
        "plan_items": saved_items,
        "review_request": review_req,
        "upstream": upstream,
    }


@router.post("/nutrition/food-logs", response_model=FoodLogResponse)
def create_food_log(
    payload: FoodLogCreate,
    current_patient: User = Depends(require_patient),
    db: Session = Depends(get_db),
):
    row = FoodLog(
        patient_id=current_patient.id,
        meal_date=payload.meal_date.strip(),
        meal_type=payload.meal_type.strip(),
        food_name=payload.food_name.strip(),
        quantity=payload.quantity,
        quantity_unit=payload.quantity_unit.strip(),
        preparation_method=payload.preparation_method.strip() if payload.preparation_method else None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/nutrition/food-logs", response_model=list[FoodLogResponse])
def list_food_logs(
    current_patient: User = Depends(require_patient),
    db: Session = Depends(get_db),
):
    return (
        db.query(FoodLog)
        .filter(FoodLog.patient_id == current_patient.id)
        .order_by(FoodLog.meal_date.desc(), FoodLog.created_at.desc())
        .all()
    )


@router.post("/nutrition/complete-analysis")
async def run_patient_complete_analysis(
    payload: IntegratedFoodAnalysisRequest,
    current_patient: User = Depends(require_patient),
    db: Session = Depends(get_db),
    client: ChatbotProxyClient = Depends(get_chatbot_proxy_client),
):
    profile_payload = _assemble_integrated_profile(
        current_patient,
        db,
        language=payload.language,
        allow_synthetic_fallback=payload.use_verified_synthetic_profile_if_incomplete,
    )

    food_logs_payload: list[dict] = []
    primary_log_id: UUID | None = None
    if payload.food_logs:
        for entry in payload.food_logs:
            log_row = FoodLog(
                patient_id=current_patient.id,
                meal_date=entry.meal_date.strip(),
                meal_type=entry.meal_type.strip(),
                food_name=entry.food_name.strip(),
                quantity=entry.quantity,
                quantity_unit=entry.quantity_unit.strip(),
                preparation_method=entry.preparation_method.strip() if entry.preparation_method else None,
            )
            db.add(log_row)
            db.flush()
            if primary_log_id is None:
                primary_log_id = log_row.id
            food_logs_payload.append(
                {
                    "meal_date": log_row.meal_date,
                    "meal_type": log_row.meal_type,
                    "food_name": log_row.food_name,
                    "quantity": log_row.quantity,
                    "quantity_unit": log_row.quantity_unit,
                    "preparation_method": log_row.preparation_method,
                }
            )
    else:
        query = db.query(FoodLog).filter(FoodLog.patient_id == current_patient.id)
        if payload.food_log_ids:
            query = query.filter(FoodLog.id.in_(payload.food_log_ids))
        existing_logs = query.order_by(FoodLog.created_at.desc()).limit(25).all()
        if not existing_logs:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Log at least one food item before running complete analysis",
            )
        primary_log_id = existing_logs[0].id
        for log_row in existing_logs:
            food_logs_payload.append(
                {
                    "meal_date": log_row.meal_date,
                    "meal_type": log_row.meal_type,
                    "food_name": log_row.food_name,
                    "quantity": log_row.quantity,
                    "quantity_unit": log_row.quantity_unit,
                    "preparation_method": log_row.preparation_method,
                }
            )

    upstream = await client.integrated_complete(
        str(current_patient.id),
        {
            "profile": profile_payload,
            "food_logs": food_logs_payload,
            "query": payload.query,
        },
    )

    persisted = _persist_analysis_and_plan(
        patient=current_patient,
        db=db,
        query_text=payload.query,
        primary_food_log_id=primary_log_id,
        upstream=upstream,
        plan_scope=payload.plan_scope,
        submit_for_review=payload.submit_for_doctor_review,
    )
    db.commit()

    return {
        "analysis_id": str(persisted["analysis_record"].id),
        "meal_plan_id": str(persisted["plan_row"].id),
        "review_request_id": (
            str(persisted["review_request"].id) if persisted["review_request"] else None
        ),
        "approval_state": (
            persisted["review_request"].approval_state
            if persisted["review_request"]
            else "NOT_SUBMITTED"
        ),
        "clinical_use_allowed": False,
        "patient_facing_rag_allowed": False,
        "live_ml_predictions_allowed": False,
        "upstream": upstream,
    }


@router.get("/nutrition/analysis", response_model=list[FoodAnalysisRecordResponse])
def list_my_food_analysis_history(
    current_patient: User = Depends(require_patient),
    db: Session = Depends(get_db),
):
    records = (
        db.query(FoodAnalysisRecord)
        .filter(FoodAnalysisRecord.patient_id == current_patient.id)
        .order_by(FoodAnalysisRecord.created_at.desc())
        .all()
    )
    result = []
    for rec in records:
        actions = (
            db.query(FoodActionSuggestion)
            .filter(FoodActionSuggestion.analysis_id == rec.id)
            .all()
        )
        result.append(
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
    return result


@router.get("/nutrition/meal-plans", response_model=list[EducationalMealPlanResponse])
def list_my_meal_plans(
    current_patient: User = Depends(require_patient),
    db: Session = Depends(get_db),
):
    plans = (
        db.query(EducationalMealPlan)
        .filter(EducationalMealPlan.patient_id == current_patient.id)
        .order_by(EducationalMealPlan.created_at.desc())
        .all()
    )
    out = []
    for plan in plans:
        items = (
            db.query(MealPlanItem)
            .filter(MealPlanItem.meal_plan_id == plan.id)
            .order_by(MealPlanItem.day_number.asc())
            .all()
        )
        out.append(
            EducationalMealPlanResponse(
                id=plan.id,
                patient_id=plan.patient_id,
                plan_scope=plan.plan_scope,
                status=plan.status,
                language=plan.language,
                source_mode=plan.source_mode,
                safety_warnings=plan.safety_warnings or [],
                plan_payload=plan.plan_payload or {},
                disclaimer=plan.disclaimer,
                clinical_use_allowed=bool(plan.clinical_use_allowed),
                patient_release_allowed=bool(plan.patient_release_allowed),
                created_at=plan.created_at,
                items=[MealPlanItemResponse.model_validate(i) for i in items],
            )
        )
    return out


@router.post("/nutrition/reviews", response_model=DoctorReviewRequestResponse)
def submit_review_request(
    payload: DoctorReviewRequestCreate,
    current_patient: User = Depends(require_patient),
    db: Session = Depends(get_db),
):
    if payload.analysis_id:
        analysis = (
            db.query(FoodAnalysisRecord)
            .filter(
                FoodAnalysisRecord.id == payload.analysis_id,
                FoodAnalysisRecord.patient_id == current_patient.id,
            )
            .first()
        )
        if analysis is None:
            raise HTTPException(status_code=404, detail="Owned food analysis not found")
    if payload.meal_plan_id:
        plan = (
            db.query(EducationalMealPlan)
            .filter(
                EducationalMealPlan.id == payload.meal_plan_id,
                EducationalMealPlan.patient_id == current_patient.id,
            )
            .first()
        )
        if plan is None:
            raise HTTPException(status_code=404, detail="Owned meal plan not found")

    assignment = (
        db.query(DoctorPatientAssignment)
        .filter(
            DoctorPatientAssignment.patient_id == current_patient.id,
            DoctorPatientAssignment.status == "active",
        )
        .order_by(DoctorPatientAssignment.assigned_at.desc())
        .first()
    )
    req = DoctorReviewRequest(
        patient_id=current_patient.id,
        assigned_doctor_id=assignment.doctor_id if assignment else None,
        analysis_id=payload.analysis_id,
        meal_plan_id=payload.meal_plan_id,
        approval_state="PENDING_DOCTOR_REVIEW",
        patient_release_allowed=False,
        clinical_use_allowed=False,
        checklist=[
            "Verify diagnosis stage and lab results",
            "Verify complete allergen profile",
            "Check medication-nutrient interactions",
        ],
        patient_notes=payload.patient_notes,
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return DoctorReviewRequestResponse.model_validate(req)


@router.get("/nutrition/reviews", response_model=list[DoctorReviewRequestResponse])
def list_my_review_requests(
    current_patient: User = Depends(require_patient),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(DoctorReviewRequest)
        .filter(DoctorReviewRequest.patient_id == current_patient.id)
        .order_by(DoctorReviewRequest.created_at.desc())
        .all()
    )
    out = []
    for req in rows:
        dec = (
            db.query(DoctorReviewDecision)
            .filter(DoctorReviewDecision.review_request_id == req.id)
            .first()
        )
        resp = DoctorReviewRequestResponse.model_validate(req)
        resp.decision = DoctorReviewDecisionResponse.model_validate(dec) if dec else None
        out.append(resp)
    return out


@router.post("/monitoring/daily", response_model=DietaryMonitoringResponse)
def upsert_daily_monitoring(
    payload: DietaryMonitoringCreate,
    current_patient: User = Depends(require_patient),
    db: Session = Depends(get_db),
):
    planned_count = len(payload.planned_meals)
    completed_count = len(payload.completed_meals)
    completion_rate = (
        round(min(1.0, completed_count / planned_count), 4)
        if planned_count > 0
        else None
    )
    snapshot = {
        "planned_count": planned_count,
        "completed_count": completed_count,
        "meal_plan_completion_rate": completion_rate,
        "water_intake_ml": payload.water_intake_ml,
        "activity_minutes": payload.activity_minutes,
        "descriptive_only": True,
    }
    existing = (
        db.query(DietaryMonitoringLog)
        .filter(
            DietaryMonitoringLog.patient_id == current_patient.id,
            DietaryMonitoringLog.log_date == payload.log_date.strip(),
        )
        .first()
    )
    if existing is None:
        row = DietaryMonitoringLog(
            patient_id=current_patient.id,
            log_date=payload.log_date.strip(),
            water_intake_ml=payload.water_intake_ml,
            activity_minutes=payload.activity_minutes,
            symptoms_notes=payload.symptoms_notes,
            meal_completion_rate=completion_rate,
            adherence_snapshot=snapshot,
            experimental_ml_predictions_used=False,
            clinical_use_allowed=False,
        )
        db.add(row)
    else:
        existing.water_intake_ml = payload.water_intake_ml
        existing.activity_minutes = payload.activity_minutes
        existing.symptoms_notes = payload.symptoms_notes
        existing.meal_completion_rate = completion_rate
        existing.adherence_snapshot = snapshot
        row = existing
    db.flush()

    create_user_notification(
        db,
        user_id=current_patient.id,
        notification_type="DIETARY_MONITORING_SUMMARY",
        title="Daily Dietary Monitoring Updated",
        message=(
            f"Monitoring logged for {payload.log_date.strip()}: "
            f"water {payload.water_intake_ml} ml, activity {payload.activity_minutes} min "
            f"(descriptive tracking only; clinical_use_allowed=False)."
        ),
        lock_screen_safe_summary="Your daily NutriCare monitoring log has been saved.",
        dedup_key=f"monitoring:{payload.log_date.strip()}",
    )
    db.commit()
    db.refresh(row)
    return row


@router.get("/monitoring/daily", response_model=list[DietaryMonitoringResponse])
def list_daily_monitoring(
    current_patient: User = Depends(require_patient),
    db: Session = Depends(get_db),
):
    return (
        db.query(DietaryMonitoringLog)
        .filter(DietaryMonitoringLog.patient_id == current_patient.id)
        .order_by(DietaryMonitoringLog.log_date.desc())
        .all()
    )


def _to_ml_profile(profile_payload: dict) -> dict:
    """Strip chatbot-only fields so StrictModel in recommendation_api validates cleanly."""
    excluded = {"season", "language"}
    return {k: v for k, v in profile_payload.items() if k not in excluded}


@router.get("/nutrition/supported-diseases")
async def get_supported_diseases(
    _current_patient: User = Depends(require_patient),
    ml_client: MLProxyClient = Depends(get_ml_proxy_client),
):
    res = await ml_client.get_supported_diseases()
    res["clinical_use_allowed"] = False
    return res


@router.post("/nutrition/explain-disease")
async def explain_disease_educational(
    payload: ExplainDiseaseRequest,
    _current_patient: User = Depends(require_patient),
    ml_client: MLProxyClient = Depends(get_ml_proxy_client),
):
    res = await ml_client.post_recommendation(
        "explain-disease",
        {"disease_name": payload.disease.strip()},
    )
    res["clinical_use_allowed"] = False
    return res


@router.post("/nutrition/explain-food")
async def explain_food_educational(
    payload: ExplainFoodRequest,
    current_patient: User = Depends(require_patient),
    db: Session = Depends(get_db),
    ml_client: MLProxyClient = Depends(get_ml_proxy_client),
):
    profile = _to_ml_profile(
        _assemble_integrated_profile(
            current_patient,
            db,
            language=payload.language,
            allow_synthetic_fallback=True,
        )
    )
    if payload.diagnosed_conditions:
        profile["diagnosed_conditions"] = payload.diagnosed_conditions
    res = await ml_client.post_recommendation(
        "explain-food",
        {"profile": profile, "food_name": payload.food_name.strip()},
    )
    res["clinical_use_allowed"] = False
    return res


@router.post("/nutrition/food-alternatives")
async def get_food_alternatives(
    payload: FoodAlternativesRequest,
    current_patient: User = Depends(require_patient),
    db: Session = Depends(get_db),
    ml_client: MLProxyClient = Depends(get_ml_proxy_client),
):
    profile = _to_ml_profile(
        _assemble_integrated_profile(
            current_patient,
            db,
            language="english",
            allow_synthetic_fallback=payload.use_verified_synthetic_profile_if_incomplete,
        )
    )
    res = await ml_client.post_recommendation(
        "food-alternatives",
        {"profile": profile, "current_food_name": payload.food_name.strip()},
    )
    res["clinical_use_allowed"] = False
    return res


@router.post("/nutrition/generate-meal-plan")
async def generate_educational_meal_plan(
    payload: GenerateMealPlanRequest,
    current_patient: User = Depends(require_patient),
    db: Session = Depends(get_db),
    ml_client: MLProxyClient = Depends(get_ml_proxy_client),
):
    profile = _to_ml_profile(
        _assemble_integrated_profile(
            current_patient,
            db,
            language=payload.language,
            allow_synthetic_fallback=payload.use_verified_synthetic_profile_if_incomplete,
        )
    )
    logs = (
        db.query(FoodLog)
        .filter(FoodLog.patient_id == current_patient.id)
        .order_by(FoodLog.created_at.desc())
        .limit(12)
        .all()
    )
    food_logs = [
        {
            "meal_date": row.meal_date,
            "meal_type": row.meal_type,
            "food_name": row.food_name,
            "quantity": row.quantity,
            "quantity_unit": row.quantity_unit,
            "preparation_method": row.preparation_method,
        }
        for row in logs
    ]
    endpoint = "weekly-meal-plan" if payload.scope == "weekly" else "meal-plan"
    res = await ml_client.post_recommendation(
        endpoint,
        {"profile": profile, "food_logs": food_logs},
    )
    res["clinical_use_allowed"] = False
    res["scope"] = payload.scope
    return res
