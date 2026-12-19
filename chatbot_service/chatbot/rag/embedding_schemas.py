"""
NutriCare AI - Medical Text Embedding Schemas.

Strict, frozen Pydantic v2 schemas for pinned embedding model integrity,
exact tokenizer measurements, tokenizer calibration reports, recalibrated
candidate chunks, vector metadata records, numerical quality checks, storage
manifests, and pipeline summaries.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any, Literal

from pydantic import Field, field_validator, model_validator

from chatbot.rag.chunking_schemas import (
    ChunkQualityStatus,
    FreshnessStatus,
    _to_tuple,
    _validate_sha256_str,
)
from chatbot.rag.embedding_config import (
    APPROVED_MODEL_LICENSE,
    APPROVED_MODEL_PUBLISHER,
    APPROVED_MODEL_REPOSITORY,
    EMBEDDING_SCHEMA_VERSION,
    EXPECTED_EMBEDDING_DIMENSION,
    validate_model_revision_pin,
)
from chatbot.rag.source_config import (
    SUPPORTED_LANGUAGES,
    SUPPORTED_MEDICAL_DOMAINS,
    SUPPORTED_SCHEMA_VERSIONS,
    SourceConfigError,
    validate_https_url,
)
from chatbot.rag.source_schemas import (
    LicenseStatus,
    MedicalDomain,
    PERMITTED_LICENSE_STATUSES,
    RegistryBaseSchema,
    SupportedLanguage,
    _parse_str_tuple,
    _parse_strict_date,
    _validate_non_empty_text,
    _validate_optional_text,
)


_ORG_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")
_SOURCE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{2,63}$")
_SECTION_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{2,96}$")
_CHUNK_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{6,120}$")
_EMBEDDING_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{6,128}$")
_BLOCK_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{2,80}$")

EmbeddingQualityStatus = Literal["PASS", "REVIEW_REQUIRED", "FAILED", "BLOCKED"]


def _validate_slug(value: object, pattern: re.Pattern[str], field_name: str) -> str:
    trimmed = _validate_non_empty_text(value, field_name)
    if not pattern.fullmatch(trimmed):
        raise ValueError(f"Invalid {field_name} format: {trimmed!r}")
    return trimmed


# ==========================================================
# 1. PINNED MODEL INTEGRITY & METADATA SCHEMAS
# ==========================================================

class ModelFileIntegrityMetadata(RegistryBaseSchema):
    """Cryptographic integrity record for a single downloaded local model file."""

    filename: str
    size_bytes: int = Field(ge=1)
    sha256: str
    expected_lfs_sha256: str | None = None

    @field_validator("filename")
    @classmethod
    def validate_filename(cls, value: str) -> str:
        trimmed = _validate_non_empty_text(value, "filename")
        if "\\" in trimmed or ".." in trimmed.split("/") or trimmed.startswith("/"):
            raise ValueError(f"Unsafe model relative filename: {trimmed!r}")
        if trimmed.lower().endswith((".bin", ".pt", ".pth", ".ckpt", ".pkl", ".pickle", ".h5")):
            raise ValueError(f"Untrusted or prohibited model file extension: {trimmed!r}")
        return trimmed

    @field_validator("sha256")
    @classmethod
    def validate_hash(cls, value: str) -> str:
        return _validate_sha256_str(value, "sha256")

    @field_validator("expected_lfs_sha256")
    @classmethod
    def validate_opt_hash(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_sha256_str(value, "expected_lfs_sha256")

    @model_validator(mode="after")
    def verify_lfs_match(self) -> ModelFileIntegrityMetadata:
        if self.expected_lfs_sha256 and self.sha256 != self.expected_lfs_sha256:
            raise ValueError(
                f"SHA256 mismatch against expected LFS digest for '{self.filename}'."
            )
        return self


class EmbeddingModelMetadata(RegistryBaseSchema):
    """Verified local pretrained embedding model manifest schema."""

    schema_version: str = EMBEDDING_SCHEMA_VERSION
    model_repository: str
    model_publisher: str
    model_license: str
    model_revision: str
    downloaded_at_utc: str
    local_model_dir: str
    architecture: str
    embedding_dimension: int = Field(ge=1)
    tokenizer_type: str
    tokenizer_max_length: int = Field(ge=1)
    sentence_transformer_max_seq_length: int = Field(ge=1)
    transformer_max_position_embeddings: int = Field(ge=1)
    special_token_overhead: int = Field(ge=2)
    effective_content_token_limit: int = Field(ge=1)
    pooling_configuration: dict[str, Any]
    special_tokens: dict[str, Any]
    documented_languages: tuple[str, ...]
    known_limitations: tuple[str, ...]
    cpu_compatible: Literal[True] = True
    local_files_only_verified: bool = True
    trust_remote_code: Literal[False] = False
    model_configuration_hash: str
    tokenizer_configuration_hash: str
    total_storage_bytes: int = Field(ge=1)
    files: tuple[ModelFileIntegrityMetadata, ...]

    @field_validator("schema_version")
    @classmethod
    def validate_ver(cls, value: str) -> str:
        if value not in SUPPORTED_SCHEMA_VERSIONS:
            raise ValueError(f"Unsupported schema_version: {value!r}")
        return value

    @field_validator("model_repository")
    @classmethod
    def validate_repo(cls, value: str) -> str:
        trimmed = _validate_non_empty_text(value, "model_repository")
        if trimmed != APPROVED_MODEL_REPOSITORY:
            raise ValueError(f"Unapproved model_repository: {trimmed!r}")
        return trimmed

    @field_validator("model_publisher")
    @classmethod
    def validate_pub(cls, value: str) -> str:
        trimmed = _validate_non_empty_text(value, "model_publisher")
        if trimmed != APPROVED_MODEL_PUBLISHER:
            raise ValueError(f"Unapproved model_publisher: {trimmed!r}")
        return trimmed

    @field_validator("model_license")
    @classmethod
    def validate_lic(cls, value: str) -> str:
        trimmed = _validate_non_empty_text(value, "model_license")
        if trimmed != APPROVED_MODEL_LICENSE:
            raise ValueError(f"Unapproved model_license: {trimmed!r}")
        return trimmed

    @field_validator("model_revision")
    @classmethod
    def validate_rev(cls, value: str) -> str:
        try:
            return validate_model_revision_pin(value)
        except ValueError as error:
            raise ValueError(str(error)) from None

    @field_validator("downloaded_at_utc", "local_model_dir", "architecture", "tokenizer_type")
    @classmethod
    def validate_texts(cls, value: str, info) -> str:
        return _validate_non_empty_text(value, info.field_name)

    @field_validator("model_configuration_hash", "tokenizer_configuration_hash")
    @classmethod
    def validate_hashes(cls, value: str, info) -> str:
        return _validate_sha256_str(value, info.field_name)

    @field_validator("documented_languages", "known_limitations", mode="before")
    @classmethod
    def validate_str_tuples(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value, min_items=1, unique=False)

    @field_validator("files", mode="before")
    @classmethod
    def validate_files(cls, value: object) -> tuple:
        return _to_tuple(value)

    @field_validator("trust_remote_code", mode="before")
    @classmethod
    def reject_remote_code(cls, value: object) -> bool:
        if value is not False:
            raise ValueError("trust_remote_code must remain False.")
        return False

    @model_validator(mode="after")
    def validate_model_invariants(self) -> EmbeddingModelMetadata:
        if self.embedding_dimension != EXPECTED_EMBEDDING_DIMENSION:
            raise ValueError(f"embedding_dimension must be {EXPECTED_EMBEDDING_DIMENSION}.")
        if self.sentence_transformer_max_seq_length > self.transformer_max_position_embeddings:
            raise ValueError("sentence_transformer_max_seq_length exceeds transformer positional limit.")
        if (
            self.effective_content_token_limit
            != self.sentence_transformer_max_seq_length - self.special_token_overhead
        ):
            raise ValueError("effective_content_token_limit mismatch.")
        if not self.files:
            raise ValueError("Model manifest must list verified files.")
        if sum(f.size_bytes for f in self.files) != self.total_storage_bytes:
            raise ValueError("total_storage_bytes must match exact sum of model file sizes.")
        return self


# ==========================================================
# 2. EXACT TOKENIZER & CALIBRATION SCHEMAS
# ==========================================================

class ExactTokenizationResult(RegistryBaseSchema):
    """Exact model tokenization metrics measured with truncation disabled."""

    chunk_id: str | None = None
    source_id: str | None = None
    text_char_count: int = Field(ge=0)
    word_count: int = Field(ge=0)
    exact_content_token_count: int = Field(ge=0)
    special_token_count: int = Field(ge=0)
    exact_total_token_count: int = Field(ge=0)
    effective_max_seq_length: int = Field(ge=1)
    transformer_max_position_embeddings: int = Field(ge=1)
    exceeds_effective_limit: bool
    tokens_over_limit: int = Field(ge=0)
    unicode_script_detected: str
    unk_token_count: int = Field(ge=0)
    token_count_method: str
    model_repository: str
    model_revision: str
    truncation_applied: Literal[False] = False

    @field_validator("truncation_applied", mode="before")
    @classmethod
    def forbid_truncation(cls, value: object) -> bool:
        if value is not False:
            raise ValueError("truncation_applied must remain False during exact measurement.")
        return False

    @field_validator("model_revision")
    @classmethod
    def validate_rev(cls, value: str) -> str:
        return validate_model_revision_pin(value)

    @model_validator(mode="after")
    def validate_totals(self) -> ExactTokenizationResult:
        if self.exact_total_token_count != self.exact_content_token_count + self.special_token_count:
            raise ValueError("exact_total_token_count must equal content + special tokens.")
        expected_exceeds = self.exact_total_token_count > self.effective_max_seq_length
        if self.exceeds_effective_limit != expected_exceeds:
            raise ValueError("exceeds_effective_limit flag inconsistent with exact_total_token_count.")
        expected_over = max(0, self.exact_total_token_count - self.effective_max_seq_length)
        if self.tokens_over_limit != expected_over:
            raise ValueError("tokens_over_limit mismatch.")
        return self


class ChunkCalibrationComparisonEntry(RegistryBaseSchema):
    """Per-chunk comparison between provisional STEP 12.7 estimate and exact tokenizer."""

    chunk_id: str
    source_id: str
    original_estimated_tokens: int = Field(ge=1)
    exact_total_token_count: int = Field(ge=1)
    token_delta: int
    effective_model_limit: int = Field(ge=1)
    requires_recalibration: bool

    @model_validator(mode="after")
    def check_delta(self) -> ChunkCalibrationComparisonEntry:
        if self.token_delta != self.exact_total_token_count - self.original_estimated_tokens:
            raise ValueError("token_delta mismatch.")
        if self.requires_recalibration != (self.exact_total_token_count > self.effective_model_limit):
            raise ValueError("requires_recalibration flag mismatch.")
        return self


class TokenizerCalibrationReport(RegistryBaseSchema):
    """Corpus-wide exact tokenizer calibration summary against STEP 12.7 candidate chunks."""

    schema_version: str = EMBEDDING_SCHEMA_VERSION
    generated_at_utc: str
    model_repository: str
    model_revision: str
    effective_model_seq_length: int = Field(ge=1)
    special_token_overhead: int = Field(ge=2)
    effective_content_token_limit: int = Field(ge=1)
    original_chunk_count: int = Field(ge=0)
    original_estimated_min: int = Field(ge=0)
    original_estimated_avg: float = Field(ge=0.0)
    original_estimated_max: int = Field(ge=0)
    exact_token_min: int = Field(ge=0)
    exact_token_avg: float = Field(ge=0.0)
    exact_token_max: int = Field(ge=0)
    exact_token_percentiles: dict[str, float]
    chunks_within_limit: int = Field(ge=0)
    chunks_exceeding_limit: int = Field(ge=0)
    delta_min: int
    delta_avg: float
    delta_max: int
    delta_distribution: dict[str, int]
    model_limitations: tuple[str, ...]
    chunk_measurements: tuple[ChunkCalibrationComparisonEntry, ...]

    @field_validator("model_limitations", mode="before")
    @classmethod
    def validate_lims(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value, min_items=1, unique=False)

    @field_validator("chunk_measurements", mode="before")
    @classmethod
    def validate_entries(cls, value: object) -> tuple:
        return _to_tuple(value)


# ==========================================================
# 3. RECALIBRATED CANDIDATE CHUNK SCHEMAS
# ==========================================================

class RecalibratedMedicalChunk(RegistryBaseSchema):
    """Versioned candidate chunk calibrated to exact model token budget."""

    recalibrated_chunk_id: str
    parent_chunk_id: str
    recalibration_part_index: int = Field(ge=0)
    recalibration_part_total: int = Field(ge=1)
    source_id: str
    organization_id: str
    document_title: str
    source_url: str
    official_document_url: str
    document_version: str | None = None
    publication_date: date | None = None
    last_updated_date: date | None = None
    language: SupportedLanguage
    medical_domains: tuple[MedicalDomain, ...]
    target_audience: str
    geographic_scope: str
    section_id: str
    heading_path: tuple[str, ...]
    chunk_index: int = Field(ge=0)
    original_block_ids: tuple[str, ...]
    original_source_locations: tuple[str, ...]
    chunk_text: str
    character_count: int = Field(ge=1)
    word_count: int = Field(ge=1)
    original_estimated_token_count: int = Field(ge=1)
    exact_content_token_count: int = Field(ge=1)
    special_token_count: int = Field(ge=2)
    exact_total_token_count: int = Field(ge=3)
    token_count_method: str
    model_repository: str
    model_revision: str
    warning_context: tuple[str, ...] = ()
    license_status: LicenseStatus
    license_reference: str | None = None
    attribution_requirements: str | None = None
    usage_restrictions: tuple[str, ...] = ()
    refresh_requirements: str | None = None
    raw_file_sha256: str
    extracted_document_sha256: str
    original_chunk_sha256: str
    recalibrated_chunk_sha256: str
    recalibration_version: str
    recalibration_reason: str
    quality_status: ChunkQualityStatus
    clinical_review_status: Literal["PENDING", "IN_REVIEW", "REJECTED"] = "PENDING"
    ingestion_allowed: Literal[False] = False
    patient_facing_allowed: Literal[False] = False
    clinical_use_allowed: Literal[False] = False

    @field_validator("recalibrated_chunk_id", "parent_chunk_id")
    @classmethod
    def validate_cids(cls, value: str, info) -> str:
        return _validate_slug(value, _CHUNK_ID_RE, info.field_name)

    @field_validator("source_id")
    @classmethod
    def validate_sid(cls, value: str) -> str:
        return _validate_slug(value, _SOURCE_ID_RE, "source_id")

    @field_validator("organization_id")
    @classmethod
    def validate_oid(cls, value: str) -> str:
        return _validate_slug(value, _ORG_ID_RE, "organization_id")

    @field_validator("section_id")
    @classmethod
    def validate_sec(cls, value: str) -> str:
        return _validate_slug(value, _SECTION_ID_RE, "section_id")

    @field_validator("source_url", "official_document_url")
    @classmethod
    def validate_urls(cls, value: str, info) -> str:
        try:
            return validate_https_url(value, field_name=info.field_name)
        except SourceConfigError as error:
            raise ValueError(str(error)) from None

    @field_validator("publication_date", "last_updated_date", mode="before")
    @classmethod
    def validate_dates(cls, value: object) -> date | None:
        return _parse_strict_date(value)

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
        for domain in domains:
            if domain not in SUPPORTED_MEDICAL_DOMAINS:
                raise ValueError(f"Unsupported medical domain: {domain}")
        return domains

    @field_validator(
        "heading_path",
        "original_block_ids",
        "original_source_locations",
        "warning_context",
        "usage_restrictions",
        mode="before",
    )
    @classmethod
    def validate_str_lists(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value, min_items=0, unique=False)

    @field_validator("model_repository")
    @classmethod
    def validate_repo(cls, value: str) -> str:
        trimmed = _validate_non_empty_text(value, "model_repository")
        if trimmed != APPROVED_MODEL_REPOSITORY:
            raise ValueError(f"Unapproved model_repository: {trimmed!r}")
        return trimmed

    @field_validator("model_revision")
    @classmethod
    def validate_rev(cls, value: str) -> str:
        return validate_model_revision_pin(value)

    @field_validator(
        "raw_file_sha256",
        "extracted_document_sha256",
        "original_chunk_sha256",
        "recalibrated_chunk_sha256",
    )
    @classmethod
    def validate_shas(cls, value: str, info) -> str:
        return _validate_sha256_str(value, info.field_name)

    @field_validator("ingestion_allowed", "patient_facing_allowed", "clinical_use_allowed", mode="before")
    @classmethod
    def forbid_unsafe(cls, value: object) -> bool:
        if value is not False:
            raise ValueError("RecalibratedMedicalChunk cannot permit ingestion, patient facing, or clinical use.")
        return False

    @model_validator(mode="after")
    def validate_recalibrated_invariants(self) -> RecalibratedMedicalChunk:
        if not self.original_block_ids or not self.original_source_locations:
            raise ValueError("original_block_ids and original_source_locations must be non-empty.")
        if self.recalibration_part_index >= self.recalibration_part_total:
            raise ValueError("recalibration_part_index must be smaller than recalibration_part_total.")
        if self.exact_total_token_count != self.exact_content_token_count + self.special_token_count:
            raise ValueError("exact_total_token_count mismatch.")
        return self


class DocumentCalibrationEntry(RegistryBaseSchema):
    """Per-document chunk recalibration inventory record."""

    source_id: str
    organization_id: str
    original_chunk_count: int = Field(ge=0)
    oversized_original_chunks: int = Field(ge=0)
    chunks_unchanged: int = Field(ge=0)
    chunks_split_successfully: int = Field(ge=0)
    chunks_flagged_review_required: int = Field(ge=0)
    recalibrated_chunk_count: int = Field(ge=0)
    max_calibrated_exact_tokens: int = Field(ge=0)
    source_coverage_verified: bool
    preservation_verified: bool
    output_filename: str | None = None
    review_reasons: tuple[str, ...] = ()

    @field_validator("review_reasons", mode="before")
    @classmethod
    def validate_reasons(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value, min_items=0, unique=False)


class CalibrationManifest(RegistryBaseSchema):
    """Manifest persisted to sources/embedding_chunk_calibration_manifest.json."""

    schema_version: str = EMBEDDING_SCHEMA_VERSION
    generated_at_utc: str
    recalibration_version: str
    model_repository: str
    model_revision: str
    effective_model_seq_length: int = Field(ge=1)
    special_token_overhead: int = Field(ge=2)
    effective_content_token_limit: int = Field(ge=1)
    recalibrated_chunk_dir: str
    original_documents_inspected: int = Field(ge=0)
    original_chunks_inspected: int = Field(ge=0)
    chunks_requiring_recalibration: int = Field(ge=0)
    chunks_successfully_recalibrated: int = Field(ge=0)
    chunks_requiring_technical_review: int = Field(ge=0)
    final_calibrated_chunks: int = Field(ge=0)
    final_embeddable_chunks: int = Field(ge=0)
    max_final_exact_token_count: int = Field(ge=0)
    silent_truncation_detected: Literal[False] = False
    documents: tuple[DocumentCalibrationEntry, ...] = ()
    clinical_use_allowed: Literal[False] = False
    patient_facing_allowed: Literal[False] = False

    @field_validator("silent_truncation_detected", "clinical_use_allowed", "patient_facing_allowed", mode="before")
    @classmethod
    def forbid_unsafe(cls, value: object) -> bool:
        if value is not False:
            raise ValueError("Unsafe calibration manifest flag must remain False.")
        return False

    @field_validator("documents", mode="before")
    @classmethod
    def validate_docs(cls, value: object) -> tuple:
        return _to_tuple(value)


# ==========================================================
# 4. INPUT VALIDATION, VECTOR METADATA & QUALITY SCHEMAS
# ==========================================================

class EmbeddingRequest(RegistryBaseSchema):
    """Strict request binding calibrated chunk hash to pinned model revision."""

    source_id: str
    recalibrated_chunk_id: str
    recalibrated_chunk_sha256: str
    model_repository: str
    model_revision: str
    exact_total_token_count: int = Field(ge=3)

    @field_validator("source_id")
    @classmethod
    def validate_sid(cls, value: str) -> str:
        return _validate_slug(value, _SOURCE_ID_RE, "source_id")

    @field_validator("recalibrated_chunk_id")
    @classmethod
    def validate_cid(cls, value: str) -> str:
        return _validate_slug(value, _CHUNK_ID_RE, "recalibrated_chunk_id")

    @field_validator("recalibrated_chunk_sha256")
    @classmethod
    def validate_sha(cls, value: str) -> str:
        return _validate_sha256_str(value, "recalibrated_chunk_sha256")

    @field_validator("model_repository")
    @classmethod
    def validate_repo(cls, value: str) -> str:
        trimmed = _validate_non_empty_text(value, "model_repository")
        if trimmed != APPROVED_MODEL_REPOSITORY:
            raise ValueError(f"Unapproved model_repository: {trimmed!r}")
        return trimmed

    @field_validator("model_revision")
    @classmethod
    def validate_rev(cls, value: str) -> str:
        return validate_model_revision_pin(value)


class EmbeddingInputValidationResult(RegistryBaseSchema):
    """Fail-closed validation summary authorizing or blocking embedding inputs."""

    source_id: str
    is_permitted: bool
    freshness_status: FreshnessStatus
    checks: tuple[tuple[str, bool], ...] = ()
    permitted_chunk_count: int = Field(ge=0)
    excluded_chunk_count: int = Field(ge=0)
    excluded_reasons: tuple[str, ...] = ()
    clinical_approval_granted: Literal[False] = False
    ingestion_allowed: Literal[False] = False
    patient_facing_allowed: Literal[False] = False

    @field_validator("excluded_reasons", mode="before")
    @classmethod
    def validate_reasons(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value, min_items=0, unique=False)

    @field_validator("clinical_approval_granted", "ingestion_allowed", "patient_facing_allowed", mode="before")
    @classmethod
    def forbid_flags(cls, value: object) -> bool:
        if value is not False:
            raise ValueError("Embedding input validation cannot grant approval or production eligibility.")
        return False


class EmbeddingVectorMetadata(RegistryBaseSchema):
    """Complete provenance & integrity metadata record aligned 1-to-1 with matrix row."""

    embedding_id: str
    original_chunk_id: str
    recalibrated_chunk_id: str
    source_id: str
    organization_id: str
    document_title: str
    source_url: str
    original_block_ids: tuple[str, ...]
    original_source_locations: tuple[str, ...]
    heading_path: tuple[str, ...]
    language: SupportedLanguage
    medical_domains: tuple[MedicalDomain, ...]
    raw_file_sha256: str
    extracted_document_sha256: str
    original_chunk_sha256: str
    recalibrated_chunk_sha256: str
    model_repository: str
    model_revision: str
    model_configuration_hash: str
    tokenizer_configuration_hash: str
    exact_token_count: int = Field(ge=3)
    token_count_method: str
    embedding_dimension: int = Field(ge=1)
    embedding_dtype: Literal["float32"] = "float32"
    embedding_normalized: Literal[True] = True
    vector_row_index: int = Field(ge=0)
    vector_sha256: str
    license_status: LicenseStatus
    license_reference: str | None = None
    attribution_requirements: str | None = None
    usage_restrictions: tuple[str, ...] = ()
    refresh_requirements: str | None = None
    clinical_review_status: Literal["PENDING", "IN_REVIEW", "REJECTED"] = "PENDING"
    ingestion_allowed: Literal[False] = False
    patient_facing_allowed: Literal[False] = False
    clinical_use_allowed: Literal[False] = False

    @field_validator("embedding_id")
    @classmethod
    def validate_eid(cls, value: str) -> str:
        return _validate_slug(value, _EMBEDDING_ID_RE, "embedding_id")

    @field_validator("original_chunk_id", "recalibrated_chunk_id")
    @classmethod
    def validate_cids(cls, value: str, info) -> str:
        return _validate_slug(value, _CHUNK_ID_RE, info.field_name)

    @field_validator("source_id")
    @classmethod
    def validate_sid(cls, value: str) -> str:
        return _validate_slug(value, _SOURCE_ID_RE, "source_id")

    @field_validator("organization_id")
    @classmethod
    def validate_oid(cls, value: str) -> str:
        return _validate_slug(value, _ORG_ID_RE, "organization_id")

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
        for domain in domains:
            if domain not in SUPPORTED_MEDICAL_DOMAINS:
                raise ValueError(f"Unsupported medical domain: {domain}")
        return domains

    @field_validator(
        "original_block_ids",
        "original_source_locations",
        "heading_path",
        "usage_restrictions",
        mode="before",
    )
    @classmethod
    def validate_lists(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value, min_items=0, unique=False)

    @field_validator("model_repository")
    @classmethod
    def validate_repo(cls, value: str) -> str:
        trimmed = _validate_non_empty_text(value, "model_repository")
        if trimmed != APPROVED_MODEL_REPOSITORY:
            raise ValueError(f"Unapproved model_repository: {trimmed!r}")
        return trimmed

    @field_validator("model_revision")
    @classmethod
    def validate_rev(cls, value: str) -> str:
        return validate_model_revision_pin(value)

    @field_validator(
        "raw_file_sha256",
        "extracted_document_sha256",
        "original_chunk_sha256",
        "recalibrated_chunk_sha256",
        "model_configuration_hash",
        "tokenizer_configuration_hash",
        "vector_sha256",
    )
    @classmethod
    def validate_shas(cls, value: str, info) -> str:
        return _validate_sha256_str(value, info.field_name)

    @field_validator("embedding_dimension")
    @classmethod
    def validate_dim(cls, value: int) -> int:
        if value != EXPECTED_EMBEDDING_DIMENSION:
            raise ValueError(f"embedding_dimension must be {EXPECTED_EMBEDDING_DIMENSION}.")
        return value

    @field_validator("ingestion_allowed", "patient_facing_allowed", "clinical_use_allowed", mode="before")
    @classmethod
    def forbid_unsafe(cls, value: object) -> bool:
        if value is not False:
            raise ValueError("EmbeddingVectorMetadata cannot enable ingestion, patient facing, or clinical use.")
        return False

    @model_validator(mode="after")
    def validate_refs(self) -> EmbeddingVectorMetadata:
        if not self.original_block_ids or not self.original_source_locations:
            raise ValueError("original_block_ids and original_source_locations cannot be empty.")
        if self.license_status not in PERMITTED_LICENSE_STATUSES or not self.license_reference:
            raise ValueError("Verified permitted license_status and license_reference required.")
        return self


class EmbeddingQualityResult(RegistryBaseSchema):
    """Numerical, integrity, normalization, and provenance validation result."""

    quality_status: EmbeddingQualityStatus
    is_valid: bool
    checks: tuple[tuple[str, bool], ...] = ()
    vector_count: int = Field(ge=0)
    embedding_dimension: int = Field(ge=0)
    matrix_dtype: str
    nan_vector_count: int = Field(ge=0)
    inf_vector_count: int = Field(ge=0)
    zero_vector_count: int = Field(ge=0)
    min_l2_norm: float = Field(ge=0.0)
    max_l2_norm: float = Field(ge=0.0)
    duplicate_embedding_ids: int = Field(ge=0)
    suspicious_identical_vector_pairs: int = Field(ge=0)
    warnings: tuple[str, ...] = ()
    failure_reasons: tuple[str, ...] = ()
    clinical_approval_granted: Literal[False] = False
    ingestion_allowed: Literal[False] = False
    patient_facing_allowed: Literal[False] = False

    @field_validator("warnings", "failure_reasons", mode="before")
    @classmethod
    def validate_lists(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value, min_items=0, unique=False)


# ==========================================================
# 5. STORAGE MANIFEST, INVENTORY & PIPELINE RESULT SCHEMAS
# ==========================================================

class EmbeddingDocumentInventoryEntry(RegistryBaseSchema):
    """Per-document STEP 12.8 accounting row."""

    source_id: str
    organization_id: str
    document_title: str
    original_chunk_count: int = Field(ge=0)
    embedding_permission_status: str
    source_freshness_status: FreshnessStatus
    oversized_chunk_count: int = Field(ge=0)
    recalibrated_chunk_count: int = Field(ge=0)
    final_embedded_chunk_count: int = Field(ge=0)
    excluded_chunk_count: int = Field(ge=0)
    source_coverage_ratio: float = Field(ge=0.0, le=1.0)
    clinical_review_status: Literal["PENDING", "IN_REVIEW", "REJECTED"] = "PENDING"
    ingestion_allowed: Literal[False] = False
    patient_facing_allowed: Literal[False] = False
    notes: tuple[str, ...] = ()

    @field_validator("notes", mode="before")
    @classmethod
    def validate_notes(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value, min_items=0, unique=False)


class EmbeddingStorageManifest(RegistryBaseSchema):
    """Manifest persisted to embeddings/candidate_review/embedding_manifest.json."""

    schema_version: str = EMBEDDING_SCHEMA_VERSION
    generated_at_utc: str
    matrix_filename: str
    metadata_filename: str
    matrix_shape: tuple[int, int]
    matrix_dtype: Literal["float32"] = "float32"
    matrix_sha256: str
    metadata_sha256: str
    total_storage_bytes: int = Field(ge=1)
    model_repository: str
    model_revision: str
    model_configuration_hash: str
    tokenizer_configuration_hash: str
    effective_model_seq_length: int = Field(ge=1)
    embedding_dimension: int = Field(ge=1)
    vector_count: int = Field(ge=1)
    source_document_count: int = Field(ge=1)
    calibrated_chunk_count: int = Field(ge=1)
    normalized: Literal[True] = True
    l2_norm_min: float = Field(ge=0.0)
    l2_norm_max: float = Field(ge=0.0)
    clinical_use_allowed: Literal[False] = False
    patient_facing_allowed: Literal[False] = False
    ingestion_allowed: Literal[False] = False
    license_restrictions: tuple[str, ...] = ()

    @field_validator("matrix_sha256", "metadata_sha256", "model_configuration_hash", "tokenizer_configuration_hash")
    @classmethod
    def validate_shas(cls, value: str, info) -> str:
        return _validate_sha256_str(value, info.field_name)

    @field_validator("model_repository")
    @classmethod
    def validate_repo(cls, value: str) -> str:
        trimmed = _validate_non_empty_text(value, "model_repository")
        if trimmed != APPROVED_MODEL_REPOSITORY:
            raise ValueError(f"Unapproved model_repository: {trimmed!r}")
        return trimmed

    @field_validator("model_revision")
    @classmethod
    def validate_rev(cls, value: str) -> str:
        return validate_model_revision_pin(value)

    @field_validator("license_restrictions", mode="before")
    @classmethod
    def validate_res(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value, min_items=0, unique=False)

    @field_validator("clinical_use_allowed", "patient_facing_allowed", "ingestion_allowed", mode="before")
    @classmethod
    def forbid_unsafe(cls, value: object) -> bool:
        if value is not False:
            raise ValueError("Storage manifest cannot allow clinical, patient-facing, or production ingestion use.")
        return False

    @model_validator(mode="after")
    def validate_shape_counts(self) -> EmbeddingStorageManifest:
        if self.matrix_shape != (self.vector_count, self.embedding_dimension):
            raise ValueError("matrix_shape must match (vector_count, embedding_dimension).")
        return self


class EmbeddingSummary(RegistryBaseSchema):
    """Top-level metrics summarizing STEP 12.8 execution."""

    documents_inspected: int = Field(ge=0)
    documents_permitted: int = Field(ge=0)
    documents_blocked: int = Field(ge=0)
    original_chunks_inspected: int = Field(ge=0)
    chunks_permitted: int = Field(ge=0)
    chunks_requiring_recalibration: int = Field(ge=0)
    chunks_successfully_recalibrated: int = Field(ge=0)
    chunks_requiring_technical_review: int = Field(ge=0)
    final_calibrated_chunks: int = Field(ge=0)
    successfully_embedded_chunks: int = Field(ge=0)
    failed_embeddings: int = Field(ge=0)
    embedding_matrix_shape: tuple[int, int]
    embedding_dimension: int = Field(ge=1)
    embedding_dtype: str
    total_embedding_storage_bytes: int = Field(ge=0)
    overall_source_coverage_ratio: float = Field(ge=0.0, le=1.0)
    batch_size_used: int = Field(ge=1)
    execution_device: Literal["cpu"] = "cpu"
    pending_clinical_reviews: int = Field(ge=0)
    approved_clinical_reviews: Literal[0] = 0
    production_eligible_documents: Literal[0] = 0
    production_eligible_chunks: Literal[0] = 0
    production_eligible_embeddings: Literal[0] = 0
    clinical_use_allowed: Literal[False] = False
    patient_facing_allowed: Literal[False] = False


class EmbeddingPipelineResult(RegistryBaseSchema):
    """Complete immutable output of EmbeddingPipeline.run()."""

    schema_version: str = EMBEDDING_SCHEMA_VERSION
    generated_at_utc: str
    model_repository: str
    model_revision: str
    summary: EmbeddingSummary
    quality_result: EmbeddingQualityResult
    storage_manifest: EmbeddingStorageManifest | None = None
    calibration_manifest: CalibrationManifest
    inventory: tuple[EmbeddingDocumentInventoryEntry, ...]

    @field_validator("inventory", mode="before")
    @classmethod
    def validate_inv(cls, value: object) -> tuple:
        return _to_tuple(value)
