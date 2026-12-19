"""
NutriCare AI - STEP 12.10 BM25 Lexical Index & Retrieval Schemas.

Strict, frozen, JSON-serializable Pydantic v2 schemas (zero pickle usage).
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field, field_validator, model_validator

from chatbot.rag.bm25_config import (
    BM25_INDEX_VERSION,
    BM25_SCHEMA_VERSION,
    MEDICAL_TOKENIZER_VERSION,
)
from chatbot.rag.chunking_schemas import FreshnessStatus, _to_tuple, _validate_sha256_str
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


class Bm25ChunkRecord(RegistryBaseSchema):
    """Row-aligned lexical chunk record persisted alongside serialized BM25 statistics."""

    doc_index: int = Field(ge=0)
    chunk_id: str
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
    token_count: int = Field(ge=1)
    chunk_text: str
    chunk_sha256: str
    raw_file_sha256: str
    extracted_document_sha256: str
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

    @field_validator("chunk_sha256", "raw_file_sha256", "extracted_document_sha256")
    @classmethod
    def validate_shas(cls, value: str, info) -> str:
        return _validate_sha256_str(value, info.field_name)

    @field_validator("ingestion_allowed", "patient_facing_allowed", "clinical_use_allowed", mode="before")
    @classmethod
    def forbid_unsafe(cls, value: object) -> bool:
        if value is not False:
            raise ValueError("Candidate BM25 record cannot enable clinical or production access.")
        return False

    @model_validator(mode="after")
    def verify_integrity(self) -> Bm25ChunkRecord:
        if self.license_status not in PERMITTED_LICENSE_STATUSES:
            raise ValueError(f"Disallowed license status: {self.license_status!r}")
        if not self.original_block_ids or not self.original_source_locations:
            raise ValueError("Provenance block IDs and locations must be non-empty.")
        return self


class Bm25SerializedIndex(RegistryBaseSchema):
    """Pure JSON representation of computed BM25 corpus statistics (no pickle)."""

    schema_version: str = BM25_SCHEMA_VERSION
    index_version: str = BM25_INDEX_VERSION
    tokenizer_version: str = MEDICAL_TOKENIZER_VERSION
    k1: float = Field(gt=0.0)
    b: float = Field(ge=0.0, le=1.0)
    corpus_size: int = Field(ge=1)
    avgdl: float = Field(gt=0.0)
    vocabulary_size: int = Field(ge=1)
    doc_lengths: tuple[int, ...]
    idf: dict[str, float]
    doc_term_freqs: tuple[dict[str, int], ...]

    @field_validator("doc_lengths", "doc_term_freqs", mode="before")
    @classmethod
    def validate_seqs(cls, value: object) -> tuple:
        return _to_tuple(value)

    @model_validator(mode="after")
    def verify_lengths(self) -> Bm25SerializedIndex:
        if len(self.doc_lengths) != self.corpus_size or len(self.doc_term_freqs) != self.corpus_size:
            raise ValueError("doc_lengths and doc_term_freqs must equal corpus_size.")
        if len(self.idf) != self.vocabulary_size:
            raise ValueError("vocabulary_size must match len(idf).")
        return self


class Bm25Manifest(RegistryBaseSchema):
    """Integrity and provenance manifest persisted to `bm25_manifest.json`."""

    schema_version: str = BM25_SCHEMA_VERSION
    index_version: str = BM25_INDEX_VERSION
    tokenizer_version: str = MEDICAL_TOKENIZER_VERSION
    generated_at_utc: str
    index_filename: str
    metadata_filename: str
    index_sha256: str
    metadata_sha256: str
    index_file_size_bytes: int = Field(ge=1)
    metadata_file_size_bytes: int = Field(ge=1)
    document_count: int = Field(ge=1)
    source_document_count: int = Field(ge=1)
    vocabulary_size: int = Field(ge=1)
    avgdl: float = Field(gt=0.0)
    k1: float = Field(gt=0.0)
    b: float = Field(ge=0.0, le=1.0)
    serialization_format: Literal["json_no_pickle"] = "json_no_pickle"
    candidate_review_only: Literal[True] = True
    clinical_use_allowed: Literal[False] = False
    patient_facing_allowed: Literal[False] = False
    ingestion_allowed: Literal[False] = False

    @field_validator("index_sha256", "metadata_sha256")
    @classmethod
    def validate_shas(cls, value: str, info) -> str:
        return _validate_sha256_str(value, info.field_name)

    @field_validator("clinical_use_allowed", "patient_facing_allowed", "ingestion_allowed", mode="before")
    @classmethod
    def forbid_unsafe(cls, value: object) -> bool:
        if value is not False:
            raise ValueError("Bm25Manifest cannot enable clinical or production use.")
        return False


class Bm25ValidationResult(RegistryBaseSchema):
    """Comprehensive verification result for BM25 lexical index."""

    quality_status: Literal["PASS", "FAILED"]
    is_valid: bool
    checks: tuple[tuple[str, bool], ...] = ()
    document_count: int = Field(ge=0)
    vocabulary_size: int = Field(ge=0)
    self_retrieval_recall_at_1: float = Field(ge=0.0, le=1.0)
    failure_reasons: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    clinical_use_allowed: Literal[False] = False
    patient_facing_allowed: Literal[False] = False

    @field_validator("failure_reasons", "warnings", mode="before")
    @classmethod
    def validate_lists(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value, min_items=0, unique=False)


class LexicalSearchHit(RegistryBaseSchema):
    """Single provenance-rich BM25 lexical search hit."""

    rank: int = Field(ge=1)
    score: float
    matched_terms: tuple[str, ...]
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


class LexicalSearchResponse(RegistryBaseSchema):
    """Complete fail-closed response envelope from Bm25Retriever."""

    query: str
    normalized_tokens: tuple[str, ...]
    retrieval_mode: Literal["candidate_research", "production"]
    top_k: int = Field(ge=1)
    total_indexed_documents: int = Field(ge=0)
    filtered_out_count: int = Field(ge=0)
    filter_reasons: tuple[str, ...] = ()
    latency_ms: float = Field(ge=0.0)
    hits: tuple[LexicalSearchHit, ...] = ()
    warnings: tuple[str, ...] = ()
    clinical_use_allowed: Literal[False] = False
    patient_facing_allowed: Literal[False] = False

    @field_validator("normalized_tokens", "filter_reasons", "warnings", mode="before")
    @classmethod
    def validate_strs(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value, min_items=0, unique=False)

    @field_validator("hits", mode="before")
    @classmethod
    def validate_hits(cls, value: object) -> tuple:
        return _to_tuple(value)
