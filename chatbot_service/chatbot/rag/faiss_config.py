"""
NutriCare AI - STEP 12.9 FAISS Vector Indexing Configuration.

Defines immutable paths, strict candidate-review isolation under
`knowledge_base/medical/indexes/faiss/candidate_review/`, inner-product cosine
metric configuration over L2-normalized 384D float32 vectors, resource caps,
and fail-closed governance defaults.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from chatbot.rag.chunking_config import DEFAULT_NHS_REFRESH_DAYS, HARD_MAX_REFRESH_DAYS
from chatbot.rag.collection_config import COLLECTION_MANIFEST_PATH
from chatbot.rag.embedding_config import (
    APPROVED_MODEL_REPOSITORY,
    EMBEDDING_MANIFEST_PATH,
    EXPECTED_EMBEDDING_DIMENSION,
    PINNED_MODEL_REVISION,
    RECALIBRATED_CHUNK_DIR,
    validate_model_revision_pin,
)
from chatbot.rag.source_config import (
    BASE_DIR,
    CLINICAL_USE_ALLOWED,
    DEFAULT_FAIL_CLOSED,
    DEFAULT_INGESTION_ALLOWED,
    DEFAULT_PATIENT_FACING_ALLOWED,
    MEDICAL_KB_DIR,
    REGISTRY_SCHEMA_VERSION,
    SOURCE_REGISTRY_DIR,
    SourceConfigError,
    resolve_safe_path,
)


INDEXES_ROOT_DIR = MEDICAL_KB_DIR / "indexes"
FAISS_INDEXES_ROOT_DIR = INDEXES_ROOT_DIR / "faiss"
FAISS_CANDIDATE_REVIEW_DIR = FAISS_INDEXES_ROOT_DIR / "candidate_review"

FAISS_INDEX_FILENAME = "candidate_faiss.index"
FAISS_METADATA_FILENAME = "candidate_faiss_metadata.jsonl"
FAISS_MANIFEST_FILENAME = "faiss_manifest.json"

FAISS_SCHEMA_VERSION = REGISTRY_SCHEMA_VERSION
FAISS_INDEX_VERSION = "nutricare-faiss-flatip/1.0.0"
FAISS_INDEX_TYPE = "IndexFlatIP"
FAISS_METRIC = "cosine_inner_product"

EXPECTED_FAISS_DIMENSION = EXPECTED_EMBEDDING_DIMENSION
DEFAULT_TOP_K = 5
MAX_TOP_K = 50
MAX_QUERY_LENGTH = 2000
MAX_INDEX_FILE_BYTES = 100 * 1024 * 1024  # 100 MiB ceiling for safety
L2_NORM_TOLERANCE = 1e-4

_SAFE_FILE_RE = re.compile(r"^[a-z0-9][a-z0-9_.-]{2,95}$")
_FORBIDDEN_INDEX_DIRS = frozenset({
    "indexes",
    "faiss",
    "production",
    "approved",
    "raw",
    "sources",
    "chunks",
    "embeddings",
})


class FaissConfigError(ValueError):
    """Raised when FAISS index configuration or path containment is unsafe."""


def resolve_faiss_artifact_path(
    filename: str,
    *,
    faiss_dir: Path = FAISS_CANDIDATE_REVIEW_DIR,
) -> Path:
    """Resolve a FAISS artifact path strictly inside candidate_review/ without pickle/traversal."""
    if not isinstance(filename, str) or not _SAFE_FILE_RE.fullmatch(filename.strip()):
        raise FaissConfigError(f"Unsafe FAISS artifact filename: {filename!r}")
    cleaned = filename.strip()
    if cleaned.lower().endswith((".pkl", ".pickle")):
        raise FaissConfigError("Pickle-based FAISS artifacts are strictly prohibited.")
    try:
        return resolve_safe_path(cleaned, allowed_root=faiss_dir, allow_absolute=False)
    except SourceConfigError as error:
        raise FaissConfigError(str(error)) from None


@dataclass(frozen=True, slots=True)
class FaissConfig:
    """Immutable, fail-closed configuration for STEP 12.9 FAISS indexing & retrieval."""

    base_dir: Path = BASE_DIR
    medical_kb_dir: Path = MEDICAL_KB_DIR
    source_registry_dir: Path = SOURCE_REGISTRY_DIR
    indexes_root_dir: Path = INDEXES_ROOT_DIR
    faiss_indexes_root_dir: Path = FAISS_INDEXES_ROOT_DIR
    faiss_candidate_dir: Path = FAISS_CANDIDATE_REVIEW_DIR
    embedding_manifest_path: Path = EMBEDDING_MANIFEST_PATH
    collection_manifest_path: Path = COLLECTION_MANIFEST_PATH
    recalibrated_chunk_dir: Path = RECALIBRATED_CHUNK_DIR
    schema_version: str = FAISS_SCHEMA_VERSION
    index_version: str = FAISS_INDEX_VERSION
    index_type: str = FAISS_INDEX_TYPE
    metric: str = FAISS_METRIC
    expected_dimension: int = EXPECTED_FAISS_DIMENSION
    model_repository: str = APPROVED_MODEL_REPOSITORY
    model_revision: str = PINNED_MODEL_REVISION
    default_top_k: int = DEFAULT_TOP_K
    max_top_k: int = MAX_TOP_K
    max_query_length: int = MAX_QUERY_LENGTH
    max_index_file_bytes: int = MAX_INDEX_FILE_BYTES
    l2_norm_tolerance: float = L2_NORM_TOLERANCE
    nhs_refresh_max_age_days: int = DEFAULT_NHS_REFRESH_DAYS
    fail_closed: bool = DEFAULT_FAIL_CLOSED
    require_manifest_sha256_check: bool = True
    require_l2_normalization: bool = True
    require_freshness_at_retrieval: bool = True
    require_eligibility_gate_at_retrieval: bool = True
    allow_pickle: bool = False
    allow_untrusted_binary_load: bool = False
    allow_production_retrieval: bool = DEFAULT_INGESTION_ALLOWED
    patient_facing_allowed: bool = DEFAULT_PATIENT_FACING_ALLOWED
    clinical_use_allowed: bool = CLINICAL_USE_ALLOWED

    def __post_init__(self) -> None:
        if self.schema_version != "1.0.0":
            raise FaissConfigError(f"Unsupported FAISS schema version: {self.schema_version!r}")
        if not isinstance(self.index_version, str) or not self.index_version.strip():
            raise FaissConfigError("index_version cannot be empty.")
        if self.index_type != FAISS_INDEX_TYPE:
            raise FaissConfigError(f"Unsupported FAISS index_type: {self.index_type!r}")
        if self.metric != FAISS_METRIC:
            raise FaissConfigError(f"Unsupported similarity metric: {self.metric!r}")
        if self.model_repository != APPROVED_MODEL_REPOSITORY:
            raise FaissConfigError(f"Unapproved model_repository: {self.model_repository!r}")
        try:
            validate_model_revision_pin(self.model_revision)
        except Exception as error:
            raise FaissConfigError(str(error)) from None

        int_bounds = (
            ("expected_dimension", self.expected_dimension, EXPECTED_FAISS_DIMENSION, EXPECTED_FAISS_DIMENSION),
            ("default_top_k", self.default_top_k, 1, MAX_TOP_K),
            ("max_top_k", self.max_top_k, 1, MAX_TOP_K),
            ("max_query_length", self.max_query_length, 32, 10_000),
            ("max_index_file_bytes", self.max_index_file_bytes, 1024, 512 * 1024 * 1024),
            ("nhs_refresh_max_age_days", self.nhs_refresh_max_age_days, 1, HARD_MAX_REFRESH_DAYS),
        )
        for name, val, lo, hi in int_bounds:
            if isinstance(val, bool) or not isinstance(val, int) or not lo <= val <= hi:
                raise FaissConfigError(f"Invalid {name}: {val!r}")
        if self.default_top_k > self.max_top_k:
            raise FaissConfigError("default_top_k cannot exceed max_top_k.")

        for name, val in (
            ("fail_closed", self.fail_closed),
            ("require_manifest_sha256_check", self.require_manifest_sha256_check),
            ("require_l2_normalization", self.require_l2_normalization),
            ("require_freshness_at_retrieval", self.require_freshness_at_retrieval),
            ("require_eligibility_gate_at_retrieval", self.require_eligibility_gate_at_retrieval),
        ):
            if val is not True:
                raise FaissConfigError(f"Mandatory FAISS safety setting '{name}' must remain True.")

        for name, val in (
            ("allow_pickle", self.allow_pickle),
            ("allow_untrusted_binary_load", self.allow_untrusted_binary_load),
            ("allow_production_retrieval", self.allow_production_retrieval),
            ("patient_facing_allowed", self.patient_facing_allowed),
            ("clinical_use_allowed", self.clinical_use_allowed),
        ):
            if val is not False:
                raise FaissConfigError(f"Mandatory FAISS restriction '{name}' must remain False.")

        kb_root = self.medical_kb_dir.resolve()
        for label, dpath in (
            ("indexes_root_dir", self.indexes_root_dir),
            ("faiss_indexes_root_dir", self.faiss_indexes_root_dir),
            ("faiss_candidate_dir", self.faiss_candidate_dir),
            ("recalibrated_chunk_dir", self.recalibrated_chunk_dir),
            ("source_registry_dir", self.source_registry_dir),
        ):
            try:
                resolve_safe_path(dpath, allowed_root=kb_root, allow_absolute=True)
            except SourceConfigError as error:
                raise FaissConfigError(f"Unsafe directory for {label}: {error}") from None

        f_cand_res = self.faiss_candidate_dir.resolve()
        f_root_res = self.faiss_indexes_root_dir.resolve()
        if (
            not f_cand_res.is_relative_to(f_root_res)
            or f_cand_res == f_root_res
            or f_cand_res.name.lower() in _FORBIDDEN_INDEX_DIRS
        ):
            raise FaissConfigError(
                "faiss_candidate_dir must be isolated under indexes/faiss/candidate_review."
            )
