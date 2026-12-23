from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, validator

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

    model_config = ConfigDict(from_attributes=True)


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
    total_active_patients: int = 0
    total_approved_doctors: int = 0
    assigned_patients: int = 0
    unassigned_patients: int = 0
    active_assignments: int = 0


class AdminPatientListItem(BaseModel):
    patient_id: UUID
    full_name: Optional[str] = None
    email: Optional[str] = None
    is_active: bool = True
    assignment_status: str = "unassigned"
    assigned_doctor_names: list[str] = Field(default_factory=list)
    active_assignment_count: int = 0


class AdminPatientListResponse(BaseModel):
    items: list[AdminPatientListItem]
    total: int
    page: int
    page_size: int


class AssignmentDetailItem(BaseModel):
    assignment_id: UUID
    doctor_id: UUID
    doctor_name: Optional[str] = None
    doctor_specialization: Optional[str] = None
    doctor_verification_status: Optional[str] = None
    patient_id: UUID
    patient_name: Optional[str] = None
    patient_email: Optional[str] = None
    assigned_at: Optional[datetime] = None
    status: str


class AssignmentListResponse(BaseModel):
    items: list[AssignmentDetailItem]
    total: int
    page: int
    page_size: int


class AssignmentReassignRequest(BaseModel):
    new_doctor_id: UUID


class DoctorAssignedPatientsResponse(BaseModel):
    doctor_id: UUID
    active_patient_count: int
    patients: list[AdminPatientListItem]
