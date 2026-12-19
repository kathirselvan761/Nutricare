from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID

from app.database import Base


class FoodLog(Base):
    __tablename__ = "food_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))
    patient_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    meal_date = Column(String(32), nullable=False)
    meal_type = Column(String(64), nullable=False)
    food_name = Column(String(256), nullable=False)
    quantity = Column(Float, nullable=False)
    quantity_unit = Column(String(32), nullable=False)
    preparation_method = Column(String(128), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=text("NOW()"), nullable=False)


class FoodAnalysisRecord(Base):
    __tablename__ = "food_analysis_records"

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))
    patient_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    food_log_id = Column(UUID(as_uuid=True), ForeignKey("food_logs.id", ondelete="SET NULL"), nullable=True)
    query_text = Column(Text, nullable=True)
    detected_language = Column(String(16), nullable=False, server_default=text("'english'"))
    matched_food_id = Column(String(128), nullable=True)
    nutrition_summary = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    missing_information = Column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    clinical_use_allowed = Column(Boolean, nullable=False, server_default=text("false"))
    created_at = Column(DateTime(timezone=True), server_default=text("NOW()"), nullable=False)


class FoodActionSuggestion(Base):
    __tablename__ = "food_action_suggestions"
    __table_args__ = (
        CheckConstraint(
            "recommended_action IN ('RETAIN_CANDIDATE', 'MODIFY_CANDIDATE', 'REDUCE_CANDIDATE', 'REPLACE_CANDIDATE', 'BLOCK_OR_AVOID')",
            name="ck_food_action_category",
        ),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))
    analysis_id = Column(UUID(as_uuid=True), ForeignKey("food_analysis_records.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    food_name = Column(String(256), nullable=False)
    recommended_action = Column(String(32), nullable=False)
    review_status = Column(String(32), nullable=False, server_default=text("'REVIEW_REQUIRED'"))
    reason = Column(Text, nullable=True)
    warnings = Column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    modifications = Column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    alternatives = Column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    evidence_status = Column(String(64), nullable=False, server_default=text("'SYNTHETIC_TEST_RULE'"))
    clinical_use_allowed = Column(Boolean, nullable=False, server_default=text("false"))
    created_at = Column(DateTime(timezone=True), server_default=text("NOW()"), nullable=False)


class EducationalMealPlan(Base):
    __tablename__ = "educational_meal_plans"
    __table_args__ = (
        CheckConstraint("plan_scope IN ('daily', 'weekly')", name="ck_meal_plan_scope"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))
    patient_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_scope = Column(String(16), nullable=False)
    status = Column(String(48), nullable=False)
    language = Column(String(16), nullable=False, server_default=text("'english'"))
    source_mode = Column(String(48), nullable=False, server_default=text("'SYNTHETIC_VERIFIED_FIXTURE'"))
    safety_warnings = Column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    plan_payload = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    disclaimer = Column(Text, nullable=False)
    clinical_use_allowed = Column(Boolean, nullable=False, server_default=text("false"))
    patient_release_allowed = Column(Boolean, nullable=False, server_default=text("false"))
    created_at = Column(DateTime(timezone=True), server_default=text("NOW()"), nullable=False)


class MealPlanItem(Base):
    __tablename__ = "meal_plan_items"
    __table_args__ = (
        UniqueConstraint("meal_plan_id", "day_number", "meal_slot", "food_name", name="uq_meal_plan_item_slot"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))
    meal_plan_id = Column(UUID(as_uuid=True), ForeignKey("educational_meal_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    day_number = Column(Integer, nullable=False, server_default=text("1"))
    meal_slot = Column(String(32), nullable=False)
    food_name = Column(String(256), nullable=False)
    food_id = Column(String(128), nullable=True)
    portion_description = Column(String(128), nullable=True)
    notes = Column(Text, nullable=True)
    allergen_safety_status = Column(String(32), nullable=False, server_default=text("'NOT_ESTABLISHED'"))


class DietaryMonitoringLog(Base):
    __tablename__ = "dietary_monitoring"
    __table_args__ = (
        UniqueConstraint("patient_id", "log_date", name="uq_dietary_monitoring_patient_date"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))
    patient_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    log_date = Column(String(32), nullable=False)
    water_intake_ml = Column(Integer, nullable=False, server_default=text("0"))
    activity_minutes = Column(Integer, nullable=False, server_default=text("0"))
    symptoms_notes = Column(Text, nullable=True)
    meal_completion_rate = Column(Float, nullable=True)
    adherence_snapshot = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    experimental_ml_predictions_used = Column(Boolean, nullable=False, server_default=text("false"))
    clinical_use_allowed = Column(Boolean, nullable=False, server_default=text("false"))
    created_at = Column(DateTime(timezone=True), server_default=text("NOW()"), nullable=False)


class DoctorReviewRequest(Base):
    __tablename__ = "doctor_review_requests"
    __table_args__ = (
        CheckConstraint(
            "approval_state IN ('PENDING_DOCTOR_REVIEW', 'APPROVED_FOR_EDUCATIONAL_REVIEW', 'REJECTED_BY_DOCTOR', 'MODIFICATION_REQUESTED')",
            name="ck_doctor_review_state",
        ),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))
    patient_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    assigned_doctor_id = Column(UUID(as_uuid=True), ForeignKey("doctors.id", ondelete="SET NULL"), nullable=True, index=True)
    analysis_id = Column(UUID(as_uuid=True), ForeignKey("food_analysis_records.id", ondelete="SET NULL"), nullable=True)
    meal_plan_id = Column(UUID(as_uuid=True), ForeignKey("educational_meal_plans.id", ondelete="SET NULL"), nullable=True)
    approval_state = Column(String(40), nullable=False, server_default=text("'PENDING_DOCTOR_REVIEW'"))
    patient_release_allowed = Column(Boolean, nullable=False, server_default=text("false"))
    clinical_use_allowed = Column(Boolean, nullable=False, server_default=text("false"))
    pending_action_count = Column(Integer, nullable=False, server_default=text("0"))
    blocked_food_count = Column(Integer, nullable=False, server_default=text("0"))
    checklist = Column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    missing_information = Column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    patient_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=text("NOW()"), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=text("NOW()"), nullable=False)


class DoctorReviewDecision(Base):
    __tablename__ = "doctor_review_decisions"
    __table_args__ = (
        CheckConstraint(
            "decision IN ('approve', 'reject', 'request_modification')",
            name="ck_doctor_decision_value",
        ),
        UniqueConstraint("review_request_id", name="uq_doctor_review_decision_request"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))
    review_request_id = Column(UUID(as_uuid=True), ForeignKey("doctor_review_requests.id", ondelete="CASCADE"), nullable=False)
    doctor_id = Column(UUID(as_uuid=True), ForeignKey("doctors.id", ondelete="RESTRICT"), nullable=False, index=True)
    decision = Column(String(32), nullable=False)
    clinical_notes = Column(Text, nullable=False)
    requested_modifications = Column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    patient_release_allowed = Column(Boolean, nullable=False, server_default=text("false"))
    clinical_use_allowed = Column(Boolean, nullable=False, server_default=text("false"))
    decided_at = Column(DateTime(timezone=True), server_default=text("NOW()"), nullable=False)


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    session_id = Column(String(64), primary_key=True)
    owner_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(120), nullable=False, server_default=text("'NutriCare Conversation'"))
    language = Column(String(16), nullable=False, server_default=text("'auto'"))
    is_deleted = Column(Boolean, nullable=False, server_default=text("false"))
    created_at_utc = Column(DateTime(timezone=True), server_default=text("NOW()"), nullable=False)
    updated_at_utc = Column(DateTime(timezone=True), server_default=text("NOW()"), nullable=False)


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (
        CheckConstraint("role IN ('user', 'assistant')", name="ck_chat_message_role"),
    )

    message_id = Column(String(64), primary_key=True)
    session_id = Column(String(64), ForeignKey("chat_sessions.session_id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(16), nullable=False)
    content = Column(Text, nullable=False)
    detected_language = Column(String(16), nullable=False, server_default=text("'english'"))
    intent = Column(String(64), nullable=False, server_default=text("'general_nutrition_hydration'"))
    response_type = Column(String(64), nullable=False, server_default=text("'educational_guidance'"))
    safety_flagged = Column(Boolean, nullable=False, server_default=text("false"))
    source_references = Column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    created_at_utc = Column(DateTime(timezone=True), server_default=text("NOW()"), nullable=False)


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_user_dedup_unique", "user_id", "dedup_key", unique=True),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    notification_type = Column(String(48), nullable=False)
    title = Column(String(160), nullable=False)
    message = Column(Text, nullable=False)
    lock_screen_safe_summary = Column(String(160), nullable=False)
    dedup_key = Column(String(128), nullable=True)
    is_read = Column(Boolean, nullable=False, server_default=text("false"))
    is_cancelled = Column(Boolean, nullable=False, server_default=text("false"))
    scheduled_for = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=text("NOW()"), nullable=False)
    read_at = Column(DateTime(timezone=True), nullable=True)


class NotificationPreference(Base):
    __tablename__ = "notification_preferences"

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    meal_reminders_enabled = Column(Boolean, nullable=False, server_default=text("true"))
    water_reminders_enabled = Column(Boolean, nullable=False, server_default=text("true"))
    food_log_reminders_enabled = Column(Boolean, nullable=False, server_default=text("true"))
    doctor_updates_enabled = Column(Boolean, nullable=False, server_default=text("true"))
    quiet_hours_start = Column(String(8), nullable=True)
    quiet_hours_end = Column(String(8), nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=text("NOW()"), nullable=False)


class FeedbackRecord(Base):
    __tablename__ = "feedback"
    __table_args__ = (
        CheckConstraint(
            "rating IN ('helpful', 'not_helpful', 'unsafe_concern', 'inaccurate_citation')",
            name="ck_feedback_rating",
        ),
    )

    feedback_id = Column(String(64), primary_key=True)
    owner_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = Column(String(64), ForeignKey("chat_sessions.session_id", ondelete="SET NULL"), nullable=True)
    message_id = Column(String(64), ForeignKey("chat_messages.message_id", ondelete="SET NULL"), nullable=True)
    rating = Column(String(32), nullable=False)
    category = Column(String(64), nullable=False, server_default=text("'general_experience'"))
    comment = Column(String(500), nullable=False, server_default=text("''"))
    created_at_utc = Column(DateTime(timezone=True), server_default=text("NOW()"), nullable=False)
