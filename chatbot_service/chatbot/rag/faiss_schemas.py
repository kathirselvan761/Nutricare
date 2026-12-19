"""
NutriCare AI - STEP 12.9 FAISS Index & Semantic Retrieval Schemas.

Strict, frozen Pydantic v2 models guaranteeing aligned vector-to-chunk
provenance, license inheritance, integrity digests, and fail-closed safety.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field, field_validator, model_validator

from chatbot.rag.chunking_schemas import FreshnessStatus, _to_tuple, _validate_sha256_str
from chatbot.rag.embedding_config import (
    APPROVED_MODEL_REPOSITORY,
    EXPECTED_EMBEDDING_DIMENSION,
    validate_model_revision_pin,
)
from chatbot.rag.faiss_config import (
    FAISS_INDEX_TYPE,
    FAISS_INDEX_VERSION,
    FAISS_METRIC,
    FAISS_SCHEMA_VERSION,
)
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


class FaissChunkRecord(RegistryBaseSchema):
    """Row-aligned metadata + verified chunk text persisted alongside FAISS index."""

    row_index: int = Field(ge=0)
    embedding_id: str
    chunk_id: str  # equals recalibrated_chunk_id
    parent_chunk_id: str
    source_id: str
    organization_id: str
    document_title: str
    source_url: str
    section_id: str
    heading_path: tuple[str, ...]
    original_block_ids: tuple[str, ...]
    original_source_locations: tuple[str, ...]
    language: SupportedLanguage
    medical_domains: tuple[MedicalDomain, ...]
    exact_token_count: int = Field(ge=3)
    chunk_text: str
    chunk_sha256: str
    raw_file_sha256: str
    extracted_document_sha256: str
    vector_sha256: str
    license_status: LicenseStatus
    license_reference: str
    attribution_requirements: str | None = None
    usage_restrictions: tuple[str, ...] = ()
    refresh_requirements: str | None = None
    clinical_review_status: Literal["PENDING", "IN_REVIEW", "REJECTED"] = "PENDING"
    ingestion_allowed: Literal[False] = False
    patient_facing_allowed: Literal[False] = False
    clinical_use_allowed: Literal[False] = False

    @field_validator("chunk_text", "document_title", "section_id", "license_reference")
    @classmethod
    def validate_non_empty(cls, value: str, info) -> str:
        return _validate_non_empty_text(value, info.field_name)

    @field_validator("source_url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        try:
            return validate_https_url(value, field_name="source_url")
        except SourceConfigError as error:
            raise ValueError(str(error)) from None

    @field_validator("language")
    @classmethod
    def validate_lang(cls, value: str) -> str:
        if value not in SUPPORTED_LANGUAGES:
            raise ValueError(f"Unsupported language: {value!r}")
        return value

    @field_validator("medical_domains", mode="before")
    @classmethod
    def validate_domains(cls, value: object) -> tuple[str, ...]:
        domains = _parse_str_tuple(value, min_items=1, unique=True)
        for d in domains:
            if d not in SUPPORTED_MEDICAL_DOMAINS:
                raise ValueError(f"Unsupported medical domain: {d}")
        return domains

    @field_validator(
        "heading_path",
        "original_block_ids",
        "original_source_locations",
        "usage_restrictions",
        mode="before",
    )
    @classmethod
    def validate_lists(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value, min_items=0, unique=False)

    @field_validator("chunk_sha256", "raw_file_sha256", "extracted_document_sha256", "vector_sha256")
    @classmethod
    def validate_shas(cls, value: str, info) -> str:
        return _validate_sha256_str(value, info.field_name)

    @field_validator("ingestion_allowed", "patient_facing_allowed", "clinical_use_allowed", mode="before")
    @classmethod
    def forbid_unsafe(cls, value: object) -> bool:
        if value is not False:
            raise ValueError("Candidate FAISS record cannot enable clinical or patient-facing use.")
        return False

    @model_validator(mode="after")
    def verify_integrity(self) -> FaissChunkRecord:
        if self.license_status not in PERMITTED_LICENSE_STATUSES:
            raise ValueError(f"Disallowed license status: {self.license_status!r}")
        if not self.original_block_ids or not self.original_source_locations:
            raise ValueError("Provenance block IDs and locations must be non-empty.")
        return self


class FaissManifest(RegistryBaseSchema):
    """Integrity and provenance manifest persisted to `faiss_manifest.json`."""

    schema_version: str = FAISS_SCHEMA_VERSION
    index_version: str = FAISS_INDEX_VERSION
    index_type: str = FAISS_INDEX_TYPE
    metric: str = FAISS_METRIC
    generated_at_utc: str
    index_filename: str
    metadata_filename: str
    index_sha256: str
    metadata_sha256: str
    index_file_size_bytes: int = Field(ge=1)
    metadata_file_size_bytes: int = Field(ge=1)
    embedding_matrix_sha256: str
    embedding_metadata_sha256: str
    model_repository: str = APPROVED_MODEL_REPOSITORY
    model_revision: str
    model_configuration_hash: str
    tokenizer_configuration_hash: str
    vector_count: int = Field(ge=1)
    embedding_dimension: int = Field(ge=1)
    source_document_count: int = Field(ge=1)
    candidate_review_only: Literal[True] = True
    clinical_use_allowed: Literal[False] = False
    patient_facing_allowed: Literal[False] = False
    ingestion_allowed: Literal[False] = False

    @field_validator(
        "index_sha256",
        "metadata_sha256",
        "embedding_matrix_sha256",
        "embedding_metadata_sha256",
        "model_configuration_hash",
        "tokenizer_configuration_hash",
    )
    @classmethod
    def validate_shas(cls, value: str, info) -> str:
        return _validate_sha256_str(value, info.field_name)

    @field_validator("model_revision")
    @classmethod
    def validate_rev(cls, value: str) -> str:
        return validate_model_revision_pin(value)

    @field_validator("embedding_dimension")
    @classmethod
    def validate_dim(cls, value: int) -> int:
        if value != EXPECTED_EMBEDDING_DIMENSION:
            raise ValueError(f"Expected dimension {EXPECTED_EMBEDDING_DIMENSION}, got {value}.")
        return value

    @field_validator("clinical_use_allowed", "patient_facing_allowed", "ingestion_allowed", mode="before")
    @classmethod
    def forbid_unsafe(cls, value: object) -> bool:
        if value is not False:
            raise ValueError("FaissManifest cannot allow clinical or production use.")
        return False


class FaissValidationResult(RegistryBaseSchema):
    """Comprehensive verification result for built or loaded FAISS index."""

    quality_status: Literal["PASS", "FAILED"]
    is_valid: bool
    checks: tuple[tuple[str, bool], ...] = ()
    vector_count: int = Field(ge=0)
    embedding_dimension: int = Field(ge=0)
    self_retrieval_recall_at_1: float = Field(ge=0.0, le=1.0)
    reconstruction_max_abs_diff: float = Field(ge=0.0)
    failure_reasons: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    clinical_use_allowed: Literal[False] = False
    patient_facing_allowed: Literal[False] = False

    @field_validator("failure_reasons", "warnings", mode="before")
    @classmethod
    def validate_lists(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value, min_items=0, unique=False)


class SemanticSearchHit(RegistryBaseSchema):
    """Single provenance-rich semantic search result."""

    rank: int = Field(ge=1)
    score: float
    chunk_id: str
    parent_chunk_id: str
    source_id: str
    organization_id: str
    document_title: str
    source_url: str
    section_id: str
    heading_path: tuple[str, ...]
    language: SupportedLanguage
    medical_domains: tuple[MedicalDomain, ...]
    original_block_ids: tuple[str, ...]
    original_source_locations: tuple[str, ...]
    chunk_text: str
    license_status: LicenseStatus
    license_reference: str
    attribution_requirements: str | None = None
    usage_restrictions: tuple[str, ...] = ()
    refresh_requirements: str | None = None
    freshness_status: FreshnessStatus
    clinical_review_status: str
    production_eligible: bool = False


class SemanticSearchResponse(RegistryBaseSchema):
    """Complete fail-closed response envelope from SemanticRetriever."""

    query: str
    retrieval_mode: Literal["candidate_research", "production"]
    top_k: int = Field(ge=1)
    total_indexed_vectors: int = Field(ge=0)
    filtered_out_count: int = Field(ge=0)
    filter_reasons: tuple[str, ...] = ()
    latency_ms: float = Field(ge=0.0)
    hits: tuple[SemanticSearchHit, ...] = ()
    warnings: tuple[str, ...] = ()
    clinical_use_allowed: Literal[False] = False
    patient_facing_allowed: Literal[False] = False

    @field_validator("filter_reasons", "warnings", mode="before")
    @classmethod
    def validate_strs(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value, min_items=0, unique=False)

    @field_validator("hits", mode="before")
    @classmethod
    def validate_hits(cls, value: object) -> tuple:
        return _to_tuple(value)
