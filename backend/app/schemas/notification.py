import re
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field, validator

ROLE_EVENT_TYPES: dict[str, frozenset[str]] = {
    "patient": frozenset(
        {
            "meal_reminder",
            "water_reminder",
            "survey_reminder",
            "appointment_update",
            "dietary_recommendation_submitted",
        }
    ),
    "doctor": frozenset(
        {"patient_assigned", "patient_survey_updated", "appointment_request"}
    ),
    "admin": frozenset(
        {"doctor_registered", "doctor_approval_request", "system_alert"}
    ),
}

_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class DeviceTokenRegisterRequest(BaseModel):
    fcm_token: str = Field(..., min_length=10, max_length=4096)
    platform: str = Field(default="android", max_length=20)

    @validator("fcm_token")
    def _clean_token(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("fcm_token cannot be blank")
        return cleaned


class DeviceTokenDeactivateRequest(BaseModel):
    fcm_token: str = Field(..., min_length=10, max_length=4096)


class DeviceTokenResponse(BaseModel):
    id: UUID
    user_id: UUID
    platform: str
    is_active: bool
    last_seen_at: Optional[datetime] = None

    class Config:
        orm_mode = True


class NotificationCreateRequest(BaseModel):
    target_user_id: Optional[UUID] = None
    event_type: str = Field(..., min_length=1, max_length=60)
    title: str = Field(..., min_length=1, max_length=200)
    message: str = Field(..., min_length=1)

    @validator("event_type")
    def _validate_event_type(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if "ai_prediction" in cleaned or "prediction" in cleaned:
            raise ValueError("AI prediction notifications are not enabled in this phase")
        return cleaned

    @validator("title", "message")
    def _clean_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned


class NotificationResponse(BaseModel):
    id: UUID
    user_id: UUID
    recipient_role: str
    event_type: str
    title: str
    message: str
    is_read: bool
    read_at: Optional[datetime] = None
    created_at: Optional[datetime] = None

    class Config:
        orm_mode = True


class NotificationListResponse(BaseModel):
    notifications: list[NotificationResponse]
    unread_count: int


class UnreadCountResponse(BaseModel):
    unread_count: int


class NotificationPreferenceUpsert(BaseModel):
    push_enabled: Optional[bool] = None
    meal_reminders_enabled: Optional[bool] = None
    water_reminders_enabled: Optional[bool] = None
    survey_reminders_enabled: Optional[bool] = None
    appointment_updates_enabled: Optional[bool] = None
    system_alerts_enabled: Optional[bool] = None
    breakfast_time: Optional[str] = None
    lunch_time: Optional[str] = None
    dinner_time: Optional[str] = None
    water_interval_minutes: Optional[int] = Field(default=None, ge=15, le=720)

    @validator("breakfast_time", "lunch_time", "dinner_time")
    def _validate_hh_mm(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not _TIME_RE.match(cleaned):
            raise ValueError("Time must be in HH:MM 24-hour format")
        return cleaned


class NotificationPreferenceResponse(BaseModel):
    user_id: UUID
    push_enabled: bool = True
    meal_reminders_enabled: bool = True
    water_reminders_enabled: bool = True
    survey_reminders_enabled: bool = True
    appointment_updates_enabled: bool = True
    system_alerts_enabled: bool = True
    breakfast_time: Optional[str] = None
    lunch_time: Optional[str] = None
    dinner_time: Optional[str] = None
    water_interval_minutes: Optional[int] = None
    updated_at: Optional[datetime] = None

    class Config:
        orm_mode = True
