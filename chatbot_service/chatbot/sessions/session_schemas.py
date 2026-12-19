"""
NutriCare AI - STEP 20 Session & Message Pydantic Schemas.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field, field_validator

from chatbot.config import MAX_MESSAGE_LENGTH
from chatbot.rag.chunking_schemas import _to_tuple
from chatbot.rag.source_schemas import RegistryBaseSchema, _validate_non_empty_text


class ChatSessionCreate(RegistryBaseSchema):
    """Request to open a persistent educational chat session."""

    title: str = Field(default="NutriCare Conversation", min_length=1, max_length=120)
    language: Literal["auto", "english", "tamil", "tanglish"] = "auto"

    @field_validator("title")
    @classmethod
    def val_title(cls, value: str) -> str:
        return _validate_non_empty_text(value, "title")


class ChatSessionInfo(RegistryBaseSchema):
    """Persisted session header record (no raw secret tokens)."""

    session_id: str
    owner_user_id: str
    title: str
    language: str
    created_at_utc: str
    updated_at_utc: str
    expires_at_utc: str
    message_count: int = Field(ge=0)


class ChatMessageRecord(RegistryBaseSchema):
    """Single stored chat turn."""

    message_id: str
    session_id: str
    role: Literal["user", "assistant"]
    content: str
    detected_language: str
    intent: str
    response_type: str
    safety_flagged: bool = False
    created_at_utc: str


class ChatSessionDetail(RegistryBaseSchema):
    """Session metadata + ordered messages."""

    session: ChatSessionInfo
    messages: tuple[ChatMessageRecord, ...] = ()

    @field_validator("messages", mode="before")
    @classmethod
    def val_msgs(cls, value: object) -> tuple:
        return _to_tuple(value)


class ChatMessageAppendRequest(RegistryBaseSchema):
    """Incoming user message appended to an authenticated conversation session."""

    message: str = Field(min_length=1, max_length=MAX_MESSAGE_LENGTH)
    language_preference: Literal["auto", "english", "tamil", "tanglish"] = "auto"

    @field_validator("message")
    @classmethod
    def val_msg(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty or whitespace.")
        return cleaned


class ChatMessageTurnResult(RegistryBaseSchema):
    """Combined session message pair returned on turn submission."""

    session_id: str
    user_message: ChatMessageRecord
    assistant_message: ChatMessageRecord
    emergency: bool
    intent: str
    clinical_use_allowed: Literal[False] = False
    patient_facing_rag_allowed: Literal[False] = False
    disclaimer: str


class RetentionCleanupResult(RegistryBaseSchema):
    """Result of TTL retention cleanup across expired sessions."""

    deleted_sessions: int = Field(ge=0)
    cutoff_utc: str
