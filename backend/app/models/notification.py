from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    recipient_role = Column(String(20), nullable=False)
    event_type = Column(String(60), nullable=False)
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    is_read = Column(Boolean, nullable=False, server_default=text("false"))
    read_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=text("NOW()"))


class NotificationPreference(Base):
    __tablename__ = "notification_preferences"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    push_enabled = Column(Boolean, nullable=False, server_default=text("true"))
    meal_reminders_enabled = Column(Boolean, nullable=False, server_default=text("true"))
    water_reminders_enabled = Column(Boolean, nullable=False, server_default=text("true"))
    survey_reminders_enabled = Column(Boolean, nullable=False, server_default=text("true"))
    appointment_updates_enabled = Column(Boolean, nullable=False, server_default=text("true"))
    system_alerts_enabled = Column(Boolean, nullable=False, server_default=text("true"))
    breakfast_time = Column(String(5), nullable=True)
    lunch_time = Column(String(5), nullable=True)
    dinner_time = Column(String(5), nullable=True)
    water_interval_minutes = Column(Integer, nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=text("NOW()"))


class DeviceToken(Base):
    __tablename__ = "device_tokens"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    fcm_token = Column(Text, unique=True, nullable=False)
    platform = Column(String(20), nullable=False, server_default=text("'android'"))
    is_active = Column(Boolean, nullable=False, server_default=text("true"))
    last_seen_at = Column(DateTime(timezone=True), server_default=text("NOW()"))
    created_at = Column(DateTime(timezone=True), server_default=text("NOW()"))
