from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field, validator

from app.schemas.auth import EMAIL_REGEX
from app.schemas.diet_survey import DietSurveyResponse
from app.schemas.health_survey import HealthSurveyResponse


class DoctorRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=150)
    email: str = Field(..., max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    phone_number: Optional[str] = Field(default=None, max_length=20)
    qualification: str = Field(..., min_length=1, max_length=150)
    specialization: str = Field(..., min_length=1, max_length=150)
    license_number: str = Field(..., min_length=1, max_length=100)

    @validator("full_name", "qualification", "specialization", "license_number")
    def _strip_non_empty(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned

    @validator("email")
    def _validate_and_normalize_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not EMAIL_REGEX.match(cleaned):
            raise ValueError("Invalid email address")
        return cleaned


class DoctorSummaryResponse(BaseModel):
    doctor_id: UUID
    user_id: UUID
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone_number: Optional[str] = None
    qualification: Optional[str] = None
    specialization: Optional[str] = None
    license_number: Optional[str] = None
    verification_status: str
    rejection_reason: Optional[str] = None
    created_at: Optional[datetime] = None


class DoctorRegisterResponse(BaseModel):
    doctor_id: UUID
    user_id: UUID
    access_token: str
    token_type: str = "bearer"
    verification_status: str
    doctor: DoctorSummaryResponse


class DoctorApprovalResponse(BaseModel):
    message: str
    doctor: DoctorSummaryResponse


class DoctorLoginRequest(BaseModel):
    email: str = Field(..., max_length=255)
    password: str = Field(..., min_length=1, max_length=128)

    @validator("email")
    def _normalize_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not EMAIL_REGEX.match(cleaned):
            raise ValueError("Invalid email address")
        return cleaned


class DoctorAuthResponse(BaseModel):
    doctor_id: UUID
    user_id: UUID
    access_token: str
    token_type: str = "bearer"
    verification_status: str
    doctor: DoctorSummaryResponse


class AssignedPatientResponse(BaseModel):
    patient_id: UUID
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone_number: Optional[str] = None
    assigned_at: Optional[datetime] = None
    assignment_status: str = "active"
    health_survey_completed: bool = False
    diet_survey_completed: bool = False


class AssignedPatientDetailResponse(BaseModel):
    patient: AssignedPatientResponse
    health_survey: Optional[HealthSurveyResponse] = None
    diet_survey: Optional[DietSurveyResponse] = None
