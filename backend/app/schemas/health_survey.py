from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, validator


class HealthSurveyCreate(BaseModel):

    patient_id: Optional[UUID] = None

    age: Optional[int] = Field(default=None, ge=1, le=120)
    gender: Optional[str] = None

    height_cm: Optional[float] = Field(default=None, gt=40.0, le=250.0)
    weight_kg: Optional[float] = Field(default=None, gt=10.0, le=300.0)
    waist_cm: Optional[float] = Field(default=None, gt=20.0, le=200.0)

    diagnosed_conditions: list[str] = []
    other_conditions: Optional[str] = None
    disease_duration: Optional[str] = None

    medications: list[str] = []
    family_history: Optional[str] = None

    activity_level: Optional[str] = None
    smoking_status: Optional[str] = None


class HealthSurveyUpdate(BaseModel):

    patient_id: Optional[UUID] = None

    age: Optional[int] = Field(default=None, ge=1, le=120)
    gender: Optional[str] = None

    height_cm: Optional[float] = Field(default=None, gt=40.0, le=250.0)
    weight_kg: Optional[float] = Field(default=None, gt=10.0, le=300.0)
    waist_cm: Optional[float] = Field(default=None, gt=20.0, le=200.0)

    diagnosed_conditions: Optional[list[str]] = None
    other_conditions: Optional[str] = None
    disease_duration: Optional[str] = None

    medications: Optional[list[str]] = None
    family_history: Optional[str] = None

    activity_level: Optional[str] = None
    smoking_status: Optional[str] = None


class HealthSurveyResponse(BaseModel):

    id: UUID
    patient_id: UUID

    age: Optional[int] = None
    gender: Optional[str] = None

    height_cm: Optional[float] = None
    weight_kg: Optional[float] = None
    waist_cm: Optional[float] = None

    diagnosed_conditions: list[str] = []
    other_conditions: Optional[str] = None
    disease_duration: Optional[str] = None

    medications: list[str] = []
    family_history: Optional[str] = None

    activity_level: Optional[str] = None
    smoking_status: Optional[str] = None

    created_at: Optional[datetime] = None

    @validator("diagnosed_conditions", "medications", pre=True)
    def _none_to_empty_list(cls, value):
        return [] if value is None else value

    model_config = ConfigDict(from_attributes=True)
