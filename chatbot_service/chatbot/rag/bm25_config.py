"""
NutriCare AI - STEP 12.10 BM25 Lexical Indexing Configuration.

Defines immutable paths, strict candidate-review isolation under
`knowledge_base/medical/indexes/bm25/candidate_review/`, JSON-only (zero-pickle)
storage invariants, BM25Okapi/Lucene parameters (`k1`, `b`), and fail-closed
retrieval governance.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from chatbot.rag.chunking_config import DEFAULT_NHS_REFRESH_DAYS, HARD_MAX_REFRESH_DAYS
from chatbot.rag.collection_config import COLLECTION_MANIFEST_PATH
from chatbot.rag.embedding_config import RECALIBRATED_CHUNK_DIR
from chatbot.rag.faiss_config import INDEXES_ROOT_DIR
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


BM25_INDEXES_ROOT_DIR = INDEXES_ROOT_DIR / "bm25"
BM25_CANDIDATE_REVIEW_DIR = BM25_INDEXES_ROOT_DIR / "candidate_review"

BM25_INDEX_FILENAME = "candidate_bm25.json"
BM25_METADATA_FILENAME = "candidate_bm25_metadata.jsonl"
BM25_MANIFEST_FILENAME = "bm25_manifest.json"

BM25_SCHEMA_VERSION = REGISTRY_SCHEMA_VERSION
BM25_INDEX_VERSION = "nutricare-bm25-lucene-idf/1.0.0"
MEDICAL_TOKENIZER_VERSION = "nutricare-medical-tokenizer/1.0.0"

DEFAULT_BM25_K1 = 1.5
DEFAULT_BM25_B = 0.75
DEFAULT_TOP_K = 5
MAX_TOP_K = 50
MAX_QUERY_LENGTH = 2000
MAX_INDEX_FILE_BYTES = 100 * 1024 * 1024

_SAFE_FILE_RE = re.compile(r"^[a-z0-9][a-z0-9_.-]{2,95}$")
_FORBIDDEN_INDEX_DIRS = frozenset({
    "indexes",
    "bm25",
    "production",
    "approved",
    "raw",
    "sources",
    "chunks",
    "embeddings",
})


class Bm25ConfigError(ValueError):
    """Raised when BM25 configuration, limits, or containment paths are unsafe."""


def resolve_bm25_artifact_path(
    filename: str,
    *,
    bm25_dir: Path = BM25_CANDIDATE_REVIEW_DIR,
) -> Path:
    """Resolve safe non-pickle JSON/JSONL artifact strictly inside candidate_review/."""
    if not isinstance(filename, str) or not _SAFE_FILE_RE.fullmatch(filename.strip()):
        raise Bm25ConfigError(f"Unsafe BM25 artifact filename: {filename!r}")
    cleaned = filename.strip()
    if not cleaned.lower().endswith((".json", ".jsonl")):
        raise Bm25ConfigError("BM25 index artifacts must use safe JSON/JSONL serialization (never pickle).")
    try:
        return resolve_safe_path(cleaned, allowed_root=bm25_dir, allow_absolute=False)
    except SourceConfigError as error:
        raise Bm25ConfigError(str(error)) from None


@dataclass(frozen=True, slots=True)
class Bm25Config:
    """Immutable, fail-closed configuration for STEP 12.10 BM25 indexing."""

    base_dir: Path = BASE_DIR
    medical_kb_dir: Path = MEDICAL_KB_DIR
    source_registry_dir: Path = SOURCE_REGISTRY_DIR
    indexes_root_dir: Path = INDEXES_ROOT_DIR
    bm25_indexes_root_dir: Path = BM25_INDEXES_ROOT_DIR
    bm25_candidate_dir: Path = BM25_CANDIDATE_REVIEW_DIR
    collection_manifest_path: Path = COLLECTION_MANIFEST_PATH
    recalibrated_chunk_dir: Path = RECALIBRATED_CHUNK_DIR
    schema_version: str = BM25_SCHEMA_VERSION
    index_version: str = BM25_INDEX_VERSION
    tokenizer_version: str = MEDICAL_TOKENIZER_VERSION
    k1: float = DEFAULT_BM25_K1
    b: float = DEFAULT_BM25_B
    default_top_k: int = DEFAULT_TOP_K
    max_top_k: int = MAX_TOP_K
    max_query_length: int = MAX_QUERY_LENGTH
    max_index_file_bytes: int = MAX_INDEX_FILE_BYTES
    nhs_refresh_max_age_days: int = DEFAULT_NHS_REFRESH_DAYS
    fail_closed: bool = DEFAULT_FAIL_CLOSED
    require_manifest_sha256_check: bool = True
    require_freshness_at_retrieval: bool = True
    require_eligibility_gate_at_retrieval: bool = True
    allow_pickle: bool = False
    allow_production_retrieval: bool = DEFAULT_INGESTION_ALLOWED
    patient_facing_allowed: bool = DEFAULT_PATIENT_FACING_ALLOWED
    clinical_use_allowed: bool = CLINICAL_USE_ALLOWED

    def __post_init__(self) -> None:
        if self.schema_version != "1.0.0":
            raise Bm25ConfigError(f"Unsupported BM25 schema version: {self.schema_version!r}")
        if not isinstance(self.k1, (int, float)) or isinstance(self.k1, bool) or not 0.1 <= float(self.k1) <= 5.0:
            raise Bm25ConfigError(f"Invalid BM25 k1 parameter: {self.k1!r}")
        if not isinstance(self.b, (int, float)) or isinstance(self.b, bool) or not 0.0 <= float(self.b) <= 1.0:
            raise Bm25ConfigError(f"Invalid BM25 b parameter: {self.b!r}")

        int_bounds = (
            ("default_top_k", self.default_top_k, 1, MAX_TOP_K),
            ("max_top_k", self.max_top_k, 1, MAX_TOP_K),
            ("max_query_length", self.max_query_length, 32, 10_000),
            ("max_index_file_bytes", self.max_index_file_bytes, 1024, 512 * 1024 * 1024),
            ("nhs_refresh_max_age_days", self.nhs_refresh_max_age_days, 1, HARD_MAX_REFRESH_DAYS),
        )
        for name, val, lo, hi in int_bounds:
            if isinstance(val, bool) or not isinstance(val, int) or not lo <= val <= hi:
                raise Bm25ConfigError(f"Invalid {name}: {val!r}")
        if self.default_top_k > self.max_top_k:
            raise Bm25ConfigError("default_top_k cannot exceed max_top_k.")

        for name, val in (
            ("fail_closed", self.fail_closed),
            ("require_manifest_sha256_check", self.require_manifest_sha256_check),
            ("require_freshness_at_retrieval", self.require_freshness_at_retrieval),
            ("require_eligibility_gate_at_retrieval", self.require_eligibility_gate_at_retrieval),
        ):
            if val is not True:
                raise Bm25ConfigError(f"Mandatory BM25 safety setting '{name}' must remain True.")

        for name, val in (
            ("allow_pickle", self.allow_pickle),
            ("allow_production_retrieval", self.allow_production_retrieval),
            ("patient_facing_allowed", self.patient_facing_allowed),
            ("clinical_use_allowed", self.clinical_use_allowed),
        ):
            if val is not False:
                raise Bm25ConfigError(f"Mandatory BM25 restriction '{name}' must remain False.")

        kb_root = self.medical_kb_dir.resolve()
        for label, dpath in (
            ("indexes_root_dir", self.indexes_root_dir),
            ("bm25_indexes_root_dir", self.bm25_indexes_root_dir),
            ("bm25_candidate_dir", self.bm25_candidate_dir),
            ("recalibrated_chunk_dir", self.recalibrated_chunk_dir),
            ("source_registry_dir", self.source_registry_dir),
        ):
            try:
                resolve_safe_path(dpath, allowed_root=kb_root, allow_absolute=True)
            except SourceConfigError as error:
                raise Bm25ConfigError(f"Unsafe directory for {label}: {error}") from None

        b_cand_res = self.bm25_candidate_dir.resolve()
        b_root_res = self.bm25_indexes_root_dir.resolve()
        if (
            not b_cand_res.is_relative_to(b_root_res)
            or b_cand_res == b_root_res
            or b_cand_res.name.lower() in _FORBIDDEN_INDEX_DIRS
        ):
            raise Bm25ConfigError(
                "bm25_candidate_dir must be isolated under indexes/bm25/candidate_review."
            )
