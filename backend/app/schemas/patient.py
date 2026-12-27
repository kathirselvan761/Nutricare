from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, validator

from app.schemas.validators import validate_nutricare_name, validate_nutricare_phone


class AnonymousPatientResponse(BaseModel):
    patient_id: UUID
    access_token: str
    token_type: str = "bearer"


class SessionRevokeResponse(BaseModel):
    message: str


class PatientProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    phone_number: Optional[str] = None

    @validator("full_name")
    def _validate_full_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return validate_nutricare_name(v)

    @validator("phone_number")
    def _validate_phone(cls, v: Optional[str]) -> Optional[str]:
        return validate_nutricare_phone(v, required=False)


class PatientPhoneUpdateRequest(BaseModel):
    phone_number: str

    @validator("phone_number")
    def _validate_required_phone(cls, v: str) -> str:
        normalized = validate_nutricare_phone(v, required=True)
        assert normalized is not None
        return normalized


class PatientProfileResponse(BaseModel):
    id: UUID
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone_number: Optional[str] = None
    phone_verified: bool = False
    role: str
    is_active: bool
    created_at: Optional[datetime] = None
    health_survey_completed: bool = False
    diet_survey_completed: bool = False

    class Config:
        orm_mode = True
