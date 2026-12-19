from datetime import datetime
from typing import Any, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class FoodLogCreate(BaseModel):
    meal_date: str = Field(..., min_length=4, max_length=32)
    meal_type: str = Field(default="lunch", min_length=1, max_length=64)
    food_name: str = Field(..., min_length=1, max_length=256)
    quantity: float = Field(..., gt=0, le=5000)
    quantity_unit: str = Field(default="g", min_length=1, max_length=32)
    preparation_method: Optional[str] = Field(default=None, max_length=128)


class FoodLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_id: UUID
    meal_date: str
    meal_type: str
    food_name: str
    quantity: float
    quantity_unit: str
    preparation_method: Optional[str] = None
    created_at: datetime


class IntegratedFoodAnalysisRequest(BaseModel):
    query: str = Field(
        default="Analyze my logged food, safety cautions, and educational alternatives.",
        min_length=1,
        max_length=2000,
    )
    food_log_ids: Optional[list[UUID]] = None
    food_logs: Optional[list[FoodLogCreate]] = None
    plan_scope: Literal["daily", "weekly"] = "daily"
    language: Literal["auto", "english", "tamil", "tanglish"] = "auto"
    submit_for_doctor_review: bool = True
    use_verified_synthetic_profile_if_incomplete: bool = False
    verified_catalogue_mode: Literal["real_database", "verified_synthetic_fixture"] = "real_database"


class FoodActionSuggestionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    analysis_id: UUID
    patient_id: UUID
    food_name: str
    recommended_action: Literal[
        "RETAIN_CANDIDATE",
        "MODIFY_CANDIDATE",
        "REDUCE_CANDIDATE",
        "REPLACE_CANDIDATE",
        "BLOCK_OR_AVOID",
    ]
    review_status: str
    reason: Optional[str] = None
    warnings: list[Any] = Field(default_factory=list)
    modifications: list[Any] = Field(default_factory=list)
    alternatives: list[Any] = Field(default_factory=list)
    evidence_status: str
    clinical_use_allowed: bool = False
    created_at: datetime


class FoodAnalysisRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_id: UUID
    food_log_id: Optional[UUID] = None
    query_text: Optional[str] = None
    detected_language: str
    matched_food_id: Optional[str] = None
    nutrition_summary: dict[str, Any] = Field(default_factory=dict)
    missing_information: list[Any] = Field(default_factory=list)
    clinical_use_allowed: bool = False
    created_at: datetime
    actions: list[FoodActionSuggestionResponse] = Field(default_factory=list)


class MealPlanItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    meal_plan_id: UUID
    day_number: int
    meal_slot: str
    food_name: str
    food_id: Optional[str] = None
    portion_description: Optional[str] = None
    notes: Optional[str] = None
    allergen_safety_status: str


class EducationalMealPlanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_id: UUID
    plan_scope: str
    status: str
    language: str
    source_mode: str
    safety_warnings: list[Any] = Field(default_factory=list)
    plan_payload: dict[str, Any] = Field(default_factory=dict)
    disclaimer: str
    clinical_use_allowed: bool = False
    patient_release_allowed: bool = False
    created_at: datetime
    items: list[MealPlanItemResponse] = Field(default_factory=list)


class DietaryMonitoringCreate(BaseModel):
    log_date: str = Field(..., min_length=4, max_length=32)
    water_intake_ml: int = Field(default=0, ge=0, le=15000)
    activity_minutes: int = Field(default=0, ge=0, le=720)
    symptoms_notes: Optional[str] = Field(default=None, max_length=1000)
    planned_meals: list[dict[str, Any]] = Field(default_factory=list, max_length=50)
    completed_meals: list[dict[str, Any]] = Field(default_factory=list, max_length=50)


class DietaryMonitoringResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_id: UUID
    log_date: str
    water_intake_ml: int
    activity_minutes: int
    symptoms_notes: Optional[str] = None
    meal_completion_rate: Optional[float] = None
    adherence_snapshot: dict[str, Any] = Field(default_factory=dict)
    experimental_ml_predictions_used: bool = False
    clinical_use_allowed: bool = False
    created_at: datetime


class DoctorPatientAssignmentCreate(BaseModel):
    doctor_id: UUID
    patient_id: UUID


class DoctorReviewRequestCreate(BaseModel):
    analysis_id: Optional[UUID] = None
    meal_plan_id: Optional[UUID] = None
    patient_notes: Optional[str] = Field(default=None, max_length=1000)


class DoctorReviewDecisionCreate(BaseModel):
    decision: Literal["approve", "reject", "request_modification"]
    clinical_notes: str = Field(..., min_length=3, max_length=2000)
    requested_modifications: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("clinical_notes")
    @classmethod
    def _non_blank_notes(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Clinical notes cannot be blank")
        return cleaned


class DoctorReviewDecisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    review_request_id: UUID
    doctor_id: UUID
    decision: str
    clinical_notes: str
    requested_modifications: list[str] = Field(default_factory=list)
    patient_release_allowed: bool = False
    clinical_use_allowed: bool = False
    decided_at: datetime


class DoctorReviewRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_id: UUID
    assigned_doctor_id: Optional[UUID] = None
    analysis_id: Optional[UUID] = None
    meal_plan_id: Optional[UUID] = None
    approval_state: str
    patient_release_allowed: bool = False
    clinical_use_allowed: bool = False
    pending_action_count: int
    blocked_food_count: int
    checklist: list[Any] = Field(default_factory=list)
    missing_information: list[Any] = Field(default_factory=list)
    patient_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    decision: Optional[DoctorReviewDecisionResponse] = None


_MEDICATION_SCHEDULE_TERMS = (
    "prescribe",
    "prescription",
    "medication schedule",
    "dosage schedule",
    "insulin dose",
    "metformin dose",
    "tablet dose",
)


class NotificationCreate(BaseModel):
    notification_type: Literal[
        "MEAL_REMINDER",
        "WATER_REMINDER",
        "FOOD_LOG_REMINDER",
        "FOLLOW_UP_REMINDER",
        "DIETARY_MONITORING_SUMMARY",
    ]
    title: str = Field(..., min_length=1, max_length=160)
    message: str = Field(..., min_length=1, max_length=1000)
    lock_screen_safe_summary: Optional[str] = Field(default=None, max_length=160)
    dedup_key: Optional[str] = Field(default=None, max_length=128)
    scheduled_for: Optional[datetime] = None

    @field_validator("title", "message")
    @classmethod
    def _block_medication_prescribing(cls, value: str) -> str:
        lowered = value.casefold()
        for term in _MEDICATION_SCHEDULE_TERMS:
            if term in lowered:
                raise ValueError("Notifications cannot prescribe or schedule medications")
        return value.strip()


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    notification_type: str
    title: str
    message: str
    lock_screen_safe_summary: str
    dedup_key: Optional[str] = None
    is_read: bool = False
    is_cancelled: bool = False
    scheduled_for: Optional[datetime] = None
    created_at: datetime
    read_at: Optional[datetime] = None


class NotificationPreferenceUpdate(BaseModel):
    meal_reminders_enabled: Optional[bool] = None
    water_reminders_enabled: Optional[bool] = None
    food_log_reminders_enabled: Optional[bool] = None
    doctor_updates_enabled: Optional[bool] = None
    quiet_hours_start: Optional[str] = Field(default=None, max_length=8)
    quiet_hours_end: Optional[str] = Field(default=None, max_length=8)


class NotificationPreferenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    meal_reminders_enabled: bool = True
    water_reminders_enabled: bool = True
    food_log_reminders_enabled: bool = True
    doctor_updates_enabled: bool = True
    quiet_hours_start: Optional[str] = None
    quiet_hours_end: Optional[str] = None
    updated_at: datetime
