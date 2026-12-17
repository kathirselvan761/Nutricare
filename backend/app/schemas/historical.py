from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field, validator

ALLOWED_MEAL_CATEGORIES = frozenset({"breakfast", "lunch", "dinner", "snack"})


class PatientPreferenceUpsert(BaseModel):
    fitness_goal: Optional[str] = Field(default=None, max_length=100)
    cuisine_preferences: Optional[list[str]] = None
    dietary_notes: Optional[str] = None

    @validator("fitness_goal")
    def _validate_fitness_goal(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("fitness_goal cannot be empty")
        return cleaned

    @validator("cuisine_preferences")
    def _validate_cuisine_preferences(cls, value: Optional[list[str]]) -> Optional[list[str]]:
        if value is None:
            return None
        cleaned = [item.strip() for item in value if isinstance(item, str) and item.strip()]
        if len(cleaned) != len(value):
            raise ValueError("cuisine_preferences items must be non-empty strings")
        return cleaned


class PatientPreferenceResponse(BaseModel):
    id: UUID
    patient_id: UUID
    fitness_goal: Optional[str] = None
    cuisine_preferences: list[str] = []
    dietary_notes: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @validator("cuisine_preferences", pre=True)
    def _none_to_empty_list(cls, value):
        return [] if value is None else value

    class Config:
        orm_mode = True


class PatientFoodLogCreate(BaseModel):
    food_name: str = Field(..., min_length=1, max_length=200)
    cuisine_type: Optional[str] = Field(default=None, max_length=100)
    meal_category: str = Field(..., max_length=30)
    consumed_at: datetime
    quantity_value: Optional[float] = Field(default=None, gt=0.0)
    quantity_unit: Optional[str] = Field(default=None, max_length=50)
    notes: Optional[str] = None

    @validator("food_name")
    def _validate_food_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("food_name cannot be blank")
        return cleaned

    @validator("meal_category")
    def _validate_meal_category(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in ALLOWED_MEAL_CATEGORIES:
            raise ValueError(
                f"meal_category must be one of: {', '.join(sorted(ALLOWED_MEAL_CATEGORIES))}"
            )
        return cleaned

    @validator("consumed_at")
    def _ensure_utc_datetime(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class PatientFoodLogResponse(BaseModel):
    id: UUID
    patient_id: UUID
    food_name: str
    cuisine_type: Optional[str] = None
    meal_category: str
    consumed_at: datetime
    quantity_value: Optional[float] = None
    quantity_unit: Optional[str] = None
    notes: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        orm_mode = True


class PatientWeeklyComplianceResponse(BaseModel):
    id: UUID
    patient_id: UUID
    iso_year: int
    week_of_year: int
    month: int
    health_compliance_rate: Optional[float] = None
    previous_week_compliance: Optional[float] = None
    weekly_compliance_change: Optional[float] = None
    compliance_rolling_3weeks: Optional[float] = None
    compliance_rolling_4weeks: Optional[float] = None
    compliance_std_4weeks: Optional[float] = None
    calculation_version: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        orm_mode = True


class PatientQuarterlyHealthSnapshotResponse(BaseModel):
    id: UUID
    patient_id: UUID
    snapshot_year: int
    quarter: int
    source_health_survey_id: Optional[UUID] = None
    current_bmi: float
    previous_quarter_bmi: Optional[float] = None
    bmi_change: Optional[float] = None
    quarterly_bmi_difference: Optional[float] = None
    bmi_rolling_2quarters: Optional[float] = None
    compliance_rate: Optional[float] = None
    previous_quarter_compliance: Optional[float] = None
    compliance_improvement: Optional[float] = None
    quarterly_compliance_difference: Optional[float] = None
    compliance_rolling_2quarters: Optional[float] = None
    condition_severity_change: Optional[float] = None
    nutritional_gap_score: Optional[float] = None
    health_trend: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        orm_mode = True
