from datetime import date, datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field, root_validator, validator

ALLOWED_MEAL_TYPES = (
    "Breakfast",
    "Mid-Morning",
    "Lunch",
    "Evening Snack",
    "Dinner",
)


class DoctorRecommendationMealInput(BaseModel):
    meal_type: str = Field(..., min_length=1, max_length=40)
    meal_time: Optional[str] = Field(default=None, max_length=40)
    food_name: str = Field(..., min_length=1, max_length=200)
    quantity: Optional[float] = Field(default=None, gt=0)
    unit: Optional[str] = Field(default=None, max_length=60)
    preparation_notes: Optional[str] = Field(default=None, max_length=1000)
    additional_notes: Optional[str] = Field(default=None, max_length=1000)
    sort_order: Optional[int] = Field(default=None, ge=0)

    @validator("meal_type")
    def _validate_meal_type(cls, v: str) -> str:
        cleaned = v.strip()
        if cleaned not in ALLOWED_MEAL_TYPES:
            raise ValueError(
                f"meal_type must be one of: {', '.join(ALLOWED_MEAL_TYPES)}"
            )
        return cleaned

    @validator("food_name")
    def _validate_food_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("food_name cannot be blank")
        return cleaned

    @validator("meal_time", "unit", "preparation_notes", "additional_notes")
    def _strip_optional_text(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned if cleaned else None


class DoctorRecommendationMealResponse(BaseModel):
    id: UUID
    recommendation_id: UUID
    meal_type: str
    meal_time: Optional[str] = None
    food_name: str
    quantity: Optional[float] = None
    unit: Optional[str] = None
    preparation_notes: Optional[str] = None
    additional_notes: Optional[str] = None
    sort_order: int = 0
    created_at: Optional[datetime] = None

    class Config:
        orm_mode = True


class DoctorRecommendationCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    summary: Optional[str] = Field(default=None, max_length=4000)
    dietary_objective: Optional[str] = Field(default=None, max_length=300)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    doctor_comments: Optional[str] = Field(default=None, max_length=4000)
    source_analysis_id: Optional[UUID] = None
    meals: list[DoctorRecommendationMealInput] = Field(default_factory=list)

    @validator("title")
    def _validate_title(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("title cannot be blank")
        return cleaned

    @validator("summary", "dietary_objective", "doctor_comments")
    def _strip_optional_fields(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned if cleaned else None

    @root_validator
    def _validate_date_range(cls, values):
        start = values.get("start_date")
        end = values.get("end_date")
        if start is not None and end is not None and end < start:
            raise ValueError("end_date must be on or after start_date")
        return values


class DoctorRecommendationUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    summary: Optional[str] = Field(default=None, max_length=4000)
    dietary_objective: Optional[str] = Field(default=None, max_length=300)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    doctor_comments: Optional[str] = Field(default=None, max_length=4000)
    meals: Optional[list[DoctorRecommendationMealInput]] = None

    @validator("title")
    def _validate_title_if_present(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("title cannot be blank")
        return cleaned

    @validator("summary", "dietary_objective", "doctor_comments")
    def _strip_optional_fields(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned if cleaned else None


class DoctorRecommendationResponse(BaseModel):
    id: UUID
    patient_id: UUID
    doctor_id: UUID
    title: str
    summary: Optional[str] = None
    dietary_objective: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: str
    doctor_comments: Optional[str] = None
    source_analysis_id: Optional[UUID] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
    meals: list[DoctorRecommendationMealResponse] = Field(default_factory=list)

    class Config:
        orm_mode = True


class PatientRecommendationMealResponse(BaseModel):
    meal_type: str
    meal_time: Optional[str] = None
    food_name: str
    quantity: Optional[float] = None
    unit: Optional[str] = None
    preparation_notes: Optional[str] = None
    additional_notes: Optional[str] = None
    sort_order: int = 0

    class Config:
        orm_mode = True


class PatientRecommendationResponse(BaseModel):
    recommendation_id: UUID
    title: str
    summary: Optional[str] = None
    dietary_objective: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: str
    doctor_comments: Optional[str] = None
    doctor_name: Optional[str] = None
    doctor_specialization: Optional[str] = None
    created_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
    meals: list[PatientRecommendationMealResponse] = Field(default_factory=list)
