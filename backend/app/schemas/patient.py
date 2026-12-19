from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class AnonymousPatientResponse(BaseModel):
    patient_id: UUID
    access_token: str
    token_type: str = "bearer"


class SessionRevokeResponse(BaseModel):
    message: str


class PatientProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    phone_number: Optional[str] = None


class PatientProfileResponse(BaseModel):
    id: UUID
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone_number: Optional[str] = None
    role: str
    is_active: bool
    created_at: Optional[datetime] = None
    health_survey_completed: bool = False
    diet_survey_completed: bool = False

    model_config = ConfigDict(from_attributes=True)
