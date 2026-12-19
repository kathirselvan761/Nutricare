"""
NutriCare AI - STEP 27 Strict Feedback Schemas.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field, field_validator

from chatbot.rag.source_schemas import RegistryBaseSchema, _validate_non_empty_text


FeedbackRating = Literal["helpful", "not_helpful", "unsafe_concern", "inaccurate_citation"]


class FeedbackCreateRequest(RegistryBaseSchema):
    """Non-clinical user feedback payload."""

    session_id: str | None = Field(default=None, max_length=64)
    message_id: str | None = Field(default=None, max_length=64)
    rating: FeedbackRating
    category: str = Field(default="general_experience", min_length=1, max_length=64)
    comment: str = Field(default="", max_length=500)

    @field_validator("category")
    @classmethod
    def val_cat(cls, value: str) -> str:
        return _validate_non_empty_text(value, "category")


class FeedbackRecord(RegistryBaseSchema):
    """Stored anonymized/owner-isolated feedback entry."""

    feedback_id: str
    owner_user_id: str
    session_id: str | None = None
    message_id: str | None = None
    rating: FeedbackRating
    category: str
    comment: str = ""
    created_at_utc: str


class FeedbackSummary(RegistryBaseSchema):
    """Aggregated non-PII feedback telemetry counts."""

    total_feedback_count: int = Field(ge=0)
    by_rating: dict[str, int]
    by_category: dict[str, int]
