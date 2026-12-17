from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field, validator

from app.schemas.auth import EMAIL_REGEX


class AdminLoginRequest(BaseModel):
    email: str = Field(..., max_length=255)
    password: str = Field(..., min_length=1, max_length=128)

    @validator("email")
    def _normalize_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not EMAIL_REGEX.match(cleaned):
            raise ValueError("Invalid email address")
        return cleaned


class AdminProfileResponse(BaseModel):
    id: UUID
    full_name: Optional[str] = None
    email: Optional[str] = None
    role: str
    is_active: bool
    created_at: Optional[datetime] = None

    class Config:
        orm_mode = True


class AdminAuthResponse(BaseModel):
    admin_id: UUID
    access_token: str
    token_type: str = "bearer"
    profile: AdminProfileResponse


class AdminOverviewResponse(BaseModel):
    admin_id: UUID
    email: Optional[str] = None
    role: str
    total_patients: int
    total_health_surveys: int
    total_diet_surveys: int


class AdminPatientSummaryResponse(BaseModel):
    patient_id: UUID
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone_number: Optional[str] = None
    is_active: bool = True
    created_at: Optional[datetime] = None
    assigned_doctor_id: Optional[UUID] = None
    assigned_doctor_name: Optional[str] = None
    assigned_doctor_email: Optional[str] = None
    assignment_status: Optional[str] = None


class AdminPatientDetailResponse(AdminPatientSummaryResponse):
    health_survey_completed: bool = False
    diet_survey_completed: bool = False
    assigned_at: Optional[datetime] = None


class AdminAssignDoctorRequest(BaseModel):
    doctor_id: UUID


class AdminAssignDoctorResponse(BaseModel):
    message: str
    patient: AdminPatientDetailResponse


class AdminRejectDoctorRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)

    @validator("reason")
    def _clean_reason(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 3:
            raise ValueError("Rejection reason must be at least 3 characters")
        return cleaned


class AdminRecommendationActivityItem(BaseModel):
    recommendation_id: UUID
    patient_id: UUID
    doctor_id: UUID
    title: str
    status: str
    created_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None


class AdminRecommendationActivityResponse(BaseModel):
    total_recommendations: int
    draft_count: int
    submitted_count: int
    total_nutritional_analyses: int
    recent_items: list[AdminRecommendationActivityItem] = Field(default_factory=list)


class AdminEngineStatusResponse(BaseModel):
    ml_research_server: dict[str, Any]
    nutritional_engine: dict[str, Any]
