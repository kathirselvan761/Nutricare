"""
NutriCare AI - STEP 12.13 Strict Gemini RAG Schemas.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field, field_validator

from chatbot.config import MAX_MESSAGE_LENGTH
from chatbot.rag.chunking_schemas import FreshnessStatus, _to_tuple
from chatbot.rag.hybrid_schemas import DetectedQueryLanguage, HybridSearchHit
from chatbot.rag.source_config import SUPPORTED_MEDICAL_DOMAINS, SourceConfigError, validate_https_url
from chatbot.rag.source_schemas import LicenseStatus, MedicalDomain, RegistryBaseSchema, _parse_str_tuple, _validate_non_empty_text


RagMode = Literal["candidate_research", "production"]
RagResponseType = Literal[
    "emergency",
    "rag_grounded_research",
    "rag_fallback_no_evidence",
    "rag_fallback_validation",
    "rag_fallback_llm_unavailable",
    "production_locked",
]
LanguagePreference = Literal["auto", "english", "tamil", "tanglish"]


class RagCitation(RegistryBaseSchema):
    """Structured source citation mapping directly to a retrieved candidate chunk."""

    citation_id: str  # e.g. "[1]"
    citation_index: int = Field(ge=1)
    chunk_id: str
    document_id: str
    document_title: str
    source_organization: str
    source_url: str
    section_heading: str
    source_license: LicenseStatus
    license_reference: str
    source_freshness_status: FreshnessStatus
    clinical_review_status: Literal["PENDING", "IN_REVIEW", "REJECTED"] = "PENDING"
    attribution_requirements: str | None = None
    fusion_score: float = Field(ge=0.0)

    @field_validator("citation_id", "chunk_id", "document_id", "document_title", "source_organization", "section_heading", "license_reference")
    @classmethod
    def val_str(cls, value: str, info) -> str:
        return _validate_non_empty_text(value, info.field_name)

    @field_validator("source_url")
    @classmethod
    def val_url(cls, value: str) -> str:
        try:
            return validate_https_url(value, field_name="source_url")
        except SourceConfigError as err:
            raise ValueError(str(err)) from None


class BuiltRagContext(RegistryBaseSchema):
    """Packed and injection-sanitized medical evidence context for RAG prompting."""

    context_text: str
    included_hits: tuple[HybridSearchHit, ...] = ()
    citations: tuple[RagCitation, ...] = ()
    total_char_count: int = Field(ge=0)
    dropped_for_budget_count: int = Field(ge=0)
    sanitized_injection_markers_count: int = Field(ge=0)
    has_evidence: bool

    @field_validator("included_hits", "citations", mode="before")
    @classmethod
    def val_tups(cls, value: object) -> tuple:
        return _to_tuple(value)


class RagValidationOutcome(RegistryBaseSchema):
    """Validation decision for LLM-generated RAG output."""

    is_valid: bool
    citation_check_passed: bool
    safety_check_passed: bool
    cited_indices: tuple[int, ...] = ()
    failure_reasons: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()

    @field_validator("failure_reasons", "warnings", mode="before")
    @classmethod
    def val_strs(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value, min_items=0, unique=False)


class RagChatRequest(RegistryBaseSchema):
    """Strict RAG request contract (fail-closed default mode='production')."""

    query: str = Field(min_length=1, max_length=MAX_MESSAGE_LENGTH)
    mode: RagMode = "production"
    top_k: int = Field(default=5, ge=1, le=10)
    language_preference: LanguagePreference = "auto"
    medical_domains: tuple[MedicalDomain, ...] = ()

    @field_validator("query")
    @classmethod
    def val_query(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Query cannot be empty or whitespace.")
        return cleaned

    @field_validator("medical_domains", mode="before")
    @classmethod
    def val_doms(cls, value: object) -> tuple[str, ...]:
        doms = _parse_str_tuple(value, min_items=0, unique=True)
        for d in doms:
            if d not in SUPPORTED_MEDICAL_DOMAINS:
                raise ValueError(f"Unsupported medical domain: {d}")
        return doms


class RagChatResponse(RegistryBaseSchema):
    """Research-restricted RAG response preserving clinical_use_allowed=False."""

    success: bool
    mode: RagMode
    detected_language: DetectedQueryLanguage | str
    response_language: Literal["english", "tamil", "tanglish"]
    emergency: bool
    response_type: RagResponseType
    answer: str
    citations: tuple[RagCitation, ...] = ()
    warnings: tuple[str, ...] = ()
    validation_passed: bool
    fallback_reason: str | None = None
    model: str
    latency_ms: float = Field(ge=0.0)
    clinical_use_allowed: Literal[False] = False
    patient_facing_allowed: Literal[False] = False
    disclaimer: str

    @field_validator("citations", mode="before")
    @classmethod
    def val_cits(cls, value: object) -> tuple:
        return _to_tuple(value)

    @field_validator("warnings", mode="before")
    @classmethod
    def val_warns(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value, min_items=0, unique=False)
