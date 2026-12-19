"""
NutriCare AI - STEP 12.11 Hybrid Medical Retrieval Schemas.

Defines strict frozen Pydantic schemas covering query processing, metadata
filtering, RRF fusion results, full source governance fields requested in
STEP 12.11, and post-retrieval validation.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field, field_validator, model_validator

from chatbot.rag.chunking_schemas import FreshnessStatus, _to_tuple
from chatbot.rag.source_config import SUPPORTED_LANGUAGES, SUPPORTED_MEDICAL_DOMAINS, SourceConfigError, validate_https_url
from chatbot.rag.source_schemas import (
    LicenseStatus,
    MedicalDomain,
    PERMITTED_LICENSE_STATUSES,
    RegistryBaseSchema,
    SupportedLanguage,
    _parse_str_tuple,
    _validate_non_empty_text,
)


DetectedQueryLanguage = Literal["english", "tamil", "tanglish", "mixed", "unknown"]


class HybridMetadataFilter(RegistryBaseSchema):
    """Explicit retrieval filter criteria enforcing metadata & governance constraints."""

    medical_domains: tuple[MedicalDomain, ...] = ()
    organization_ids: tuple[str, ...] = ()
    languages: tuple[SupportedLanguage, ...] = ()
    exclude_source_ids: tuple[str, ...] = ()
    require_keyword_overlap_when_sparse: bool = False
    min_fusion_score: float = Field(default=0.0, ge=0.0)

    @field_validator("medical_domains", mode="before")
    @classmethod
    def val_domains(cls, value: object) -> tuple[str, ...]:
        domains = _parse_str_tuple(value, min_items=0, unique=True)
        for d in domains:
            if d not in SUPPORTED_MEDICAL_DOMAINS:
                raise ValueError(f"Unsupported medical domain: {d}")
        return domains

    @field_validator("languages", mode="before")
    @classmethod
    def val_langs(cls, value: object) -> tuple[str, ...]:
        langs = _parse_str_tuple(value, min_items=0, unique=True)
        for lang in langs:
            if lang not in SUPPORTED_LANGUAGES:
                raise ValueError(f"Unsupported document language: {lang}")
        return langs

    @field_validator("organization_ids", "exclude_source_ids", mode="before")
    @classmethod
    def val_ids(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value, min_items=0, unique=True)


class NormalizedQuery(RegistryBaseSchema):
    """Structured query analysis result separating original text from safe expansions."""

    original_query: str
    cleaned_query: str
    semantic_query: str
    lexical_query: str
    detected_language: DetectedQueryLanguage
    inferred_domains: tuple[MedicalDomain, ...] = ()
    matched_gloss_terms: tuple[str, ...] = ()
    normalization_applied: bool = False
    cross_lingual_gloss_applied: bool = False
    prompt_injection_suspected: bool = False
    warnings: tuple[str, ...] = ()

    @field_validator(
        "original_query",
        "cleaned_query",
        "semantic_query",
        "lexical_query",
    )
    @classmethod
    def val_texts(cls, value: str, info) -> str:
        return _validate_non_empty_text(value, info.field_name)

    @field_validator("inferred_domains", "matched_gloss_terms", "warnings", mode="before")
    @classmethod
    def val_tuples(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value, min_items=0, unique=False)


class HybridSearchHit(RegistryBaseSchema):
    """Canonical hybrid retrieval result containing complete citation & governance fields."""

    chunk_id: str
    parent_chunk_id: str
    document_id: str  # canonical source_id
    document_title: str
    source_organization: str
    source_url: str
    section_heading: str
    heading_path: tuple[str, ...]
    retrieved_content: str
    semantic_score: float = Field(ge=-1.0, le=1.0)
    lexical_score: float = Field(ge=0.0)
    fusion_score: float = Field(ge=0.0)
    retrieval_rank: int = Field(ge=1)
    source_license: LicenseStatus
    license_reference: str
    source_freshness_status: FreshnessStatus
    clinical_review_status: Literal["PENDING", "IN_REVIEW", "REJECTED"] = "PENDING"
    production_eligibility: bool = False
    language: SupportedLanguage
    medical_domains: tuple[MedicalDomain, ...]
    original_block_ids: tuple[str, ...]
    original_source_locations: tuple[str, ...]
    attribution_requirements: str | None = None
    usage_restrictions: tuple[str, ...] = ()
    matched_in_semantic: bool
    matched_in_lexical: bool

    @field_validator("chunk_id", "parent_chunk_id", "document_id", "document_title", "source_organization", "section_heading", "retrieved_content", "license_reference")
    @classmethod
    def val_non_empty(cls, value: str, info) -> str:
        return _validate_non_empty_text(value, info.field_name)

    @field_validator("source_url")
    @classmethod
    def val_url(cls, value: str) -> str:
        try:
            return validate_https_url(value, field_name="source_url")
        except SourceConfigError as error:
            raise ValueError(str(error)) from None

    @field_validator("heading_path", "original_block_ids", "original_source_locations", "usage_restrictions", "medical_domains", mode="before")
    @classmethod
    def val_lists(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value, min_items=0, unique=False)

    @model_validator(mode="after")
    def verify_governance(self) -> HybridSearchHit:
        if self.source_license not in PERMITTED_LICENSE_STATUSES:
            raise ValueError(f"Unpermitted source_license: {self.source_license!r}")
        if self.production_eligibility:
            raise ValueError("Candidate hybrid hit cannot claim production_eligibility=True.")
        return self


class HybridValidationResult(RegistryBaseSchema):
    """Post-retrieval safety & governance validation result."""

    is_valid: bool
    checks: tuple[tuple[str, bool], ...] = ()
    hit_count: int = Field(ge=0)
    failure_reasons: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()

    @field_validator("failure_reasons", "warnings", mode="before")
    @classmethod
    def val_strs(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value, min_items=0, unique=False)


class HybridSearchResponse(RegistryBaseSchema):
    """Complete fail-closed hybrid retrieval response envelope."""

    processed_query: NormalizedQuery
    retrieval_mode: Literal["candidate_research", "production"]
    top_k: int = Field(ge=1)
    semantic_candidate_count: int = Field(ge=0)
    lexical_candidate_count: int = Field(ge=0)
    filtered_out_count: int = Field(ge=0)
    filter_reasons: tuple[str, ...] = ()
    semantic_latency_ms: float = Field(ge=0.0)
    lexical_latency_ms: float = Field(ge=0.0)
    total_latency_ms: float = Field(ge=0.0)
    hits: tuple[HybridSearchHit, ...] = ()
    validation: HybridValidationResult
    warnings: tuple[str, ...] = ()
    clinical_use_allowed: Literal[False] = False
    patient_facing_allowed: Literal[False] = False

    @field_validator("filter_reasons", "warnings", mode="before")
    @classmethod
    def val_strs(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value, min_items=0, unique=False)

    @field_validator("hits", mode="before")
    @classmethod
    def val_hits(cls, value: object) -> tuple:
        return _to_tuple(value)
