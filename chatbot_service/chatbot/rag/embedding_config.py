"""
NutriCare AI - Medical Text Embedding Configuration.

Defines immutable filesystem paths, pinned model metadata, CPU-only execution
defaults, safe resource bounds, containment validation, and fail-closed safety
invariants for STEP 12.8 exact tokenizer calibration and local candidate
embedding generation.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from chatbot.rag.chunking_config import (
    CHUNKING_MANIFEST_PATH,
    CHUNKS_CANDIDATE_REVIEW_DIR,
    CHUNKS_ROOT_DIR,
    DEFAULT_NHS_REFRESH_DAYS,
    HARD_MAX_REFRESH_DAYS,
    HARD_MAX_TOTAL_CHUNKS,
    generate_chunking_output_filename,
)
from chatbot.rag.collection_config import CANDIDATE_METADATA_DIR
from chatbot.rag.source_config import (
    BASE_DIR,
    CLINICAL_USE_ALLOWED,
    DEFAULT_FAIL_CLOSED,
    DEFAULT_INGESTION_ALLOWED,
    DEFAULT_PATIENT_FACING_ALLOWED,
    MEDICAL_KB_DIR,
    REGISTRY_SCHEMA_VERSION,
    SOURCE_REGISTRY_DIR,
    SUPPORTED_LANGUAGES,
    SourceConfigError,
    resolve_safe_path,
)


# ==========================================================
# DIRECTORY AND MANIFEST PATHS
# ==========================================================

MODELS_ROOT_DIR = BASE_DIR / "models"
EMBEDDING_MODELS_ROOT_DIR = MODELS_ROOT_DIR / "embeddings"
LOCAL_EMBEDDING_MODEL_DIR = EMBEDDING_MODELS_ROOT_DIR / "multilingual_minilm_l12_v2"
MODEL_MANIFEST_FILENAME = "model_manifest.json"
MODEL_MANIFEST_PATH = LOCAL_EMBEDDING_MODEL_DIR / MODEL_MANIFEST_FILENAME

CANDIDATE_CHUNK_DIR = CHUNKS_CANDIDATE_REVIEW_DIR
RECALIBRATED_CHUNK_DIR = CHUNKS_ROOT_DIR / "embedding_calibrated_candidate_review"
CALIBRATION_MANIFEST_PATH = SOURCE_REGISTRY_DIR / "embedding_chunk_calibration_manifest.json"

CANDIDATE_EMBEDDINGS_ROOT_DIR = MEDICAL_KB_DIR / "embeddings"
CANDIDATE_EMBEDDING_OUTPUT_DIR = CANDIDATE_EMBEDDINGS_ROOT_DIR / "candidate_review"
EMBEDDING_METADATA_DIR = CANDIDATE_METADATA_DIR / "embeddings"

EMBEDDING_MATRIX_FILENAME = "candidate_embeddings.npy"
EMBEDDING_METADATA_FILENAME = "candidate_embedding_metadata.jsonl"
EMBEDDING_MANIFEST_FILENAME = "embedding_manifest.json"
EMBEDDING_MANIFEST_PATH = CANDIDATE_EMBEDDING_OUTPUT_DIR / EMBEDDING_MANIFEST_FILENAME


# ==========================================================
# APPROVED PRETRAINED EMBEDDING MODEL METADATA (PINNED)
# ==========================================================

APPROVED_MODEL_REPOSITORY = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
APPROVED_MODEL_OFFICIAL_URL = (
    "https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)
APPROVED_MODEL_PUBLISHER = "sentence-transformers"
APPROVED_MODEL_LICENSE = "apache-2.0"
PINNED_MODEL_REVISION = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"

REQUIRED_MODEL_FILES = (
    "README.md",
    "config.json",
    "config_sentence_transformers.json",
    "modules.json",
    "sentence_bert_config.json",
    "special_tokens_map.json",
    "tokenizer_config.json",
    "tokenizer.json",
    "sentencepiece.bpe.model",
    "1_Pooling/config.json",
    "model.safetensors",
)
FORBIDDEN_UNTRUSTED_MODEL_EXTENSIONS = (
    ".bin",
    ".pt",
    ".pth",
    ".ckpt",
    ".pkl",
    ".pickle",
    ".h5",
)


# ==========================================================
# RUNTIME, SEQUENCE, AND RESOURCE CONFIGURATION
# ==========================================================

EMBEDDING_SCHEMA_VERSION = REGISTRY_SCHEMA_VERSION
RECALIBRATION_ALGORITHM_VERSION = "nutricare-exact-chunk-recalibrator/1.0.0"
EMBEDDING_GENERATION_VERSION = "nutricare-embedding-generator/1.0.0"
EXACT_TOKENIZER_METHOD = "hf_transformers_fast_tokenizer_special_tokens_included"

EXPECTED_EMBEDDING_DIMENSION = 384
MODEL_EFFECTIVE_MAX_SEQ_LENGTH = 128
MODEL_TRANSFORMER_MAX_POSITION_EMBEDDINGS = 512
SPECIAL_TOKEN_OVERHEAD = 2  # <s> + </s>
EFFECTIVE_CONTENT_TOKEN_LIMIT = MODEL_EFFECTIVE_MAX_SEQ_LENGTH - SPECIAL_TOKEN_OVERHEAD  # 126

EXECUTION_DEVICE = "cpu"
PROPOSED_INITIAL_BATCH_SIZE = 16
# Adjusted conservatively to 8 from proposed 16 based on Phase A ~0.69-0.76 GB available RAM
DEFAULT_BATCH_SIZE = 8
HARD_MAX_BATCH_SIZE = 64

EMBEDDING_DTYPE = "float32"
NORMALIZE_EMBEDDINGS = True
L2_NORM_TOLERANCE = 1e-4

RECALIBRATION_OVERLAP_TOKENS = 16
MAX_INPUT_CHUNKS = 20_000
MAX_OUTPUT_VECTORS = 20_000
MAX_CALIBRATED_CHUNKS_PER_DOCUMENT = 3_000
HARD_MAX_CALIBRATED_CHUNKS_PER_DOCUMENT = 5_000
HARD_MAX_VECTORS = HARD_MAX_TOTAL_CHUNKS

SUPPORTED_EMBEDDING_LANGUAGES = SUPPORTED_LANGUAGES

_COMMIT_SHA1_RE = re.compile(r"^[0-9a-f]{40}$")
_SAFE_ARTIFACT_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_.-]{2,95}$")
_FORBIDDEN_ROOT_DIR_NAMES = frozenset({
    "chunks",
    "embeddings",
    "indexes",
    "production",
    "approved",
    "raw",
    "sources",
    "processed",
    "extraction",
    "metadata",
    "candidate_review_root_invalid",
})
_FORBIDDEN_METADATA_LEAF_NAMES = frozenset({
    "chunks",
    "indexes",
    "production",
    "approved",
    "raw",
    "sources",
    "processed",
    "extraction",
    "chunking",
    "metadata",
})


class EmbeddingConfigError(ValueError):
    """Raised when embedding configuration, bounds, or path containment are unsafe."""


def validate_model_revision_pin(revision: object) -> str:
    """Require an immutable 40-character hexadecimal Git commit SHA."""
    if not isinstance(revision, str):
        raise EmbeddingConfigError("model_revision must be a string.")
    trimmed = revision.strip().lower()
    if trimmed in {"main", "master", "head", "latest"} or not _COMMIT_SHA1_RE.fullmatch(trimmed):
        raise EmbeddingConfigError(
            "model_revision must be a pinned 40-character commit SHA (mutable branches rejected)."
        )
    return trimmed


def generate_embedding_doc_filename(source_id: str) -> str:
    """Return traversal-safe `<source_id>.json` filename."""
    try:
        return generate_chunking_output_filename(source_id)
    except Exception as error:
        raise EmbeddingConfigError(str(error)) from None


def resolve_recalibrated_chunk_path(
    source_id: str,
    *,
    recalibrated_dir: Path = RECALIBRATED_CHUNK_DIR,
) -> Path:
    """Resolve `chunks/embedding_calibrated_candidate_review/<source_id>.json` safely."""
    fname = generate_embedding_doc_filename(source_id)
    try:
        return resolve_safe_path(fname, allowed_root=recalibrated_dir, allow_absolute=False)
    except SourceConfigError as error:
        raise EmbeddingConfigError(str(error)) from None


def resolve_embedding_metadata_path(
    source_id: str,
    *,
    embedding_metadata_dir: Path = EMBEDDING_METADATA_DIR,
) -> Path:
    """Resolve `metadata/embeddings/<source_id>.json` safely."""
    fname = generate_embedding_doc_filename(source_id)
    try:
        return resolve_safe_path(
            fname,
            allowed_root=embedding_metadata_dir,
            allow_absolute=False,
        )
    except SourceConfigError as error:
        raise EmbeddingConfigError(str(error)) from None


def resolve_model_file_path(
    relpath: str,
    *,
    model_dir: Path = LOCAL_EMBEDDING_MODEL_DIR,
) -> Path:
    """Resolve an approved relative model file strictly inside `model_dir`."""
    if not isinstance(relpath, str) or not relpath.strip():
        raise EmbeddingConfigError("Model relative file path cannot be empty.")
    try:
        return resolve_safe_path(relpath.strip(), allowed_root=model_dir, allow_absolute=False)
    except SourceConfigError as error:
        raise EmbeddingConfigError(f"Unsafe model file path '{relpath}': {error}") from None


def resolve_embedding_artifact_path(
    filename: str,
    *,
    embedding_output_dir: Path = CANDIDATE_EMBEDDING_OUTPUT_DIR,
) -> Path:
    """Resolve `.npy` / `.jsonl` / `.json` output artifact inside candidate output dir."""
    if not isinstance(filename, str) or not _SAFE_ARTIFACT_NAME_RE.fullmatch(filename.strip()):
        raise EmbeddingConfigError(f"Unsafe embedding artifact filename: {filename!r}")
    if filename.strip().lower().endswith((".pkl", ".pickle")):
        raise EmbeddingConfigError("Pickle-based storage formats are strictly prohibited.")
    try:
        return resolve_safe_path(
            filename.strip(),
            allowed_root=embedding_output_dir,
            allow_absolute=False,
        )
    except SourceConfigError as error:
        raise EmbeddingConfigError(str(error)) from None


@dataclass(frozen=True, slots=True)
class EmbeddingConfig:
    """Immutable, fail-closed configuration for STEP 12.8 embedding generation."""

    base_dir: Path = BASE_DIR
    medical_kb_dir: Path = MEDICAL_KB_DIR
    source_registry_dir: Path = SOURCE_REGISTRY_DIR
    models_root_dir: Path = EMBEDDING_MODELS_ROOT_DIR
    local_model_dir: Path = LOCAL_EMBEDDING_MODEL_DIR
    model_manifest_path: Path = MODEL_MANIFEST_PATH
    candidate_chunk_dir: Path = CANDIDATE_CHUNK_DIR
    recalibrated_chunk_dir: Path = RECALIBRATED_CHUNK_DIR
    chunking_manifest_path: Path = CHUNKING_MANIFEST_PATH
    calibration_manifest_path: Path = CALIBRATION_MANIFEST_PATH
    candidate_embeddings_root_dir: Path = CANDIDATE_EMBEDDINGS_ROOT_DIR
    candidate_embedding_output_dir: Path = CANDIDATE_EMBEDDING_OUTPUT_DIR
    metadata_dir: Path = CANDIDATE_METADATA_DIR
    embedding_metadata_dir: Path = EMBEDDING_METADATA_DIR
    embedding_manifest_path: Path = EMBEDDING_MANIFEST_PATH
    model_repository: str = APPROVED_MODEL_REPOSITORY
    model_publisher: str = APPROVED_MODEL_PUBLISHER
    model_license: str = APPROVED_MODEL_LICENSE
    model_revision: str = PINNED_MODEL_REVISION
    expected_dimension: int = EXPECTED_EMBEDDING_DIMENSION
    model_max_seq_length: int = MODEL_EFFECTIVE_MAX_SEQ_LENGTH
    transformer_max_position_embeddings: int = MODEL_TRANSFORMER_MAX_POSITION_EMBEDDINGS
    special_token_overhead: int = SPECIAL_TOKEN_OVERHEAD
    recalibration_overlap_tokens: int = RECALIBRATION_OVERLAP_TOKENS
    execution_device: str = EXECUTION_DEVICE
    batch_size: int = DEFAULT_BATCH_SIZE
    batch_size_note: str = (
        "Conservative batch size 8 (adjusted from proposed 16 due to ~0.69-0.76 GB available RAM during Phase A inspection)."
    )
    embedding_dtype: str = EMBEDDING_DTYPE
    normalize_embeddings: bool = NORMALIZE_EMBEDDINGS
    l2_norm_tolerance: float = L2_NORM_TOLERANCE
    max_input_chunks: int = MAX_INPUT_CHUNKS
    max_output_vectors: int = MAX_OUTPUT_VECTORS
    max_calibrated_chunks_per_document: int = MAX_CALIBRATED_CHUNKS_PER_DOCUMENT
    nhs_refresh_max_age_days: int = DEFAULT_NHS_REFRESH_DAYS
    schema_version: str = EMBEDDING_SCHEMA_VERSION
    recalibration_version: str = RECALIBRATION_ALGORITHM_VERSION
    embedding_generation_version: str = EMBEDDING_GENERATION_VERSION
    supported_languages: tuple[str, ...] = SUPPORTED_EMBEDDING_LANGUAGES
    fail_closed: bool = DEFAULT_FAIL_CLOSED
    trust_remote_code: bool = False
    local_files_only: bool = True
    require_safetensors_only: bool = True
    require_source_permission: bool = True
    require_freshness_check: bool = True
    require_hash_verification: bool = True
    require_exact_token_validation: bool = True
    allow_silent_truncation: bool = False
    allow_automatic_approval: bool = DEFAULT_INGESTION_ALLOWED
    patient_facing_allowed: bool = DEFAULT_PATIENT_FACING_ALLOWED
    clinical_use_allowed: bool = CLINICAL_USE_ALLOWED
    allow_faiss_index_creation: bool = False
    allow_bm25_index_creation: bool = False
    allow_hybrid_retrieval: bool = False
    allow_gemini_calls: bool = False

    def __post_init__(self) -> None:
        self._validate_model_settings()
        self._validate_runtime_bounds()
        self._validate_safety_invariants()
        self._validate_directories()

    @property
    def effective_content_token_limit(self) -> int:
        return self.model_max_seq_length - self.special_token_overhead

    def _validate_model_settings(self) -> None:
        if self.model_repository != APPROVED_MODEL_REPOSITORY:
            raise EmbeddingConfigError(
                f"Unapproved model repository: {self.model_repository!r}. Must be {APPROVED_MODEL_REPOSITORY!r}."
            )
        if self.model_publisher != APPROVED_MODEL_PUBLISHER:
            raise EmbeddingConfigError(f"Unapproved model publisher: {self.model_publisher!r}")
        if self.model_license != APPROVED_MODEL_LICENSE:
            raise EmbeddingConfigError(f"Unapproved model license: {self.model_license!r}")
        validate_model_revision_pin(self.model_revision)
        if not isinstance(self.schema_version, str) or self.schema_version != "1.0.0":
            raise EmbeddingConfigError(f"Unsupported embedding schema version: {self.schema_version!r}")

    def _validate_runtime_bounds(self) -> None:
        if self.execution_device != "cpu":
            raise EmbeddingConfigError("Execution device must remain 'cpu'.")
        if self.embedding_dtype != "float32":
            raise EmbeddingConfigError("Embedding vector dtype must remain 'float32'.")
        if self.normalize_embeddings is not True:
            raise EmbeddingConfigError("normalize_embeddings must remain True.")

        int_checks = (
            ("expected_dimension", self.expected_dimension, EXPECTED_EMBEDDING_DIMENSION, EXPECTED_EMBEDDING_DIMENSION),
            ("model_max_seq_length", self.model_max_seq_length, 32, self.transformer_max_position_embeddings),
            ("transformer_max_position_embeddings", self.transformer_max_position_embeddings, 64, 512),
            ("special_token_overhead", self.special_token_overhead, 2, 16),
            ("recalibration_overlap_tokens", self.recalibration_overlap_tokens, 0, 64),
            ("batch_size", self.batch_size, 1, HARD_MAX_BATCH_SIZE),
            ("max_input_chunks", self.max_input_chunks, 1, HARD_MAX_VECTORS),
            ("max_output_vectors", self.max_output_vectors, 1, HARD_MAX_VECTORS),
            ("max_calibrated_chunks_per_document", self.max_calibrated_chunks_per_document, 1, HARD_MAX_CALIBRATED_CHUNKS_PER_DOCUMENT),
            ("nhs_refresh_max_age_days", self.nhs_refresh_max_age_days, 1, HARD_MAX_REFRESH_DAYS),
        )
        for name, val, lo, hi in int_checks:
            if isinstance(val, bool) or not isinstance(val, int) or not lo <= val <= hi:
                raise EmbeddingConfigError(f"Invalid {name}: {val!r}")

        if self.special_token_overhead >= self.model_max_seq_length:
            raise EmbeddingConfigError("special_token_overhead must be smaller than model_max_seq_length.")
        if self.recalibration_overlap_tokens >= self.effective_content_token_limit:
            raise EmbeddingConfigError("recalibration_overlap_tokens exceeds effective content token limit.")
        if self.max_output_vectors < self.max_input_chunks:
            raise EmbeddingConfigError("max_output_vectors cannot be smaller than max_input_chunks.")
        if not (1e-7 <= self.l2_norm_tolerance <= 1e-2):
            raise EmbeddingConfigError(f"Invalid l2_norm_tolerance: {self.l2_norm_tolerance!r}")
        if self.supported_languages != SUPPORTED_EMBEDDING_LANGUAGES:
            raise EmbeddingConfigError("supported_languages mismatch.")

    def _validate_safety_invariants(self) -> None:
        must_be_true = (
            ("fail_closed", self.fail_closed),
            ("local_files_only", self.local_files_only),
            ("require_safetensors_only", self.require_safetensors_only),
            ("require_source_permission", self.require_source_permission),
            ("require_freshness_check", self.require_freshness_check),
            ("require_hash_verification", self.require_hash_verification),
            ("require_exact_token_validation", self.require_exact_token_validation),
        )
        for name, val in must_be_true:
            if val is not True:
                raise EmbeddingConfigError(f"Mandatory safety flag '{name}' must remain True.")

        must_be_false = (
            ("trust_remote_code", self.trust_remote_code),
            ("allow_silent_truncation", self.allow_silent_truncation),
            ("allow_automatic_approval", self.allow_automatic_approval),
            ("patient_facing_allowed", self.patient_facing_allowed),
            ("clinical_use_allowed", self.clinical_use_allowed),
            ("allow_faiss_index_creation", self.allow_faiss_index_creation),
            ("allow_bm25_index_creation", self.allow_bm25_index_creation),
            ("allow_hybrid_retrieval", self.allow_hybrid_retrieval),
            ("allow_gemini_calls", self.allow_gemini_calls),
        )
        for name, val in must_be_false:
            if val is not False:
                raise EmbeddingConfigError(f"Mandatory safety flag '{name}' must remain False.")

    def _validate_directories(self) -> None:
        kb_root = self.medical_kb_dir.resolve()
        models_root = self.models_root_dir.resolve()

        try:
            resolve_safe_path(self.local_model_dir, allowed_root=models_root, allow_absolute=True)
            resolve_safe_path(
                self.model_manifest_path,
                allowed_root=self.local_model_dir,
                allow_absolute=True,
            )
        except SourceConfigError as error:
            raise EmbeddingConfigError(f"Unsafe local model path: {error}") from None

        if self.model_manifest_path.suffix.lower() != ".json":
            raise EmbeddingConfigError("model_manifest_path must point to a .json file.")

        for label, dpath in (
            ("source_registry_dir", self.source_registry_dir),
            ("candidate_chunk_dir", self.candidate_chunk_dir),
            ("recalibrated_chunk_dir", self.recalibrated_chunk_dir),
            ("candidate_embeddings_root_dir", self.candidate_embeddings_root_dir),
            ("candidate_embedding_output_dir", self.candidate_embedding_output_dir),
            ("metadata_dir", self.metadata_dir),
            ("embedding_metadata_dir", self.embedding_metadata_dir),
        ):
            try:
                resolve_safe_path(dpath, allowed_root=kb_root, allow_absolute=True)
            except SourceConfigError as error:
                raise EmbeddingConfigError(f"Unsafe directory for {label}: {error}") from None

        # Candidate-review isolation checks
        recal_res = self.recalibrated_chunk_dir.resolve()
        cand_res = self.candidate_chunk_dir.resolve()
        emb_out_res = self.candidate_embedding_output_dir.resolve()
        emb_root_res = self.candidate_embeddings_root_dir.resolve()
        emb_meta_res = self.embedding_metadata_dir.resolve()
        meta_root_res = self.metadata_dir.resolve()

        if (
            not recal_res.is_relative_to(CHUNKS_ROOT_DIR.resolve())
            and not recal_res.is_relative_to(cand_res.parent.resolve())
        ):
            raise EmbeddingConfigError("recalibrated_chunk_dir must reside under chunks root.")
        if recal_res == cand_res or recal_res == cand_res.parent.resolve() or recal_res.name.lower() in _FORBIDDEN_ROOT_DIR_NAMES:
            raise EmbeddingConfigError(
                "recalibrated_chunk_dir must remain isolated from STEP 12.7 chunks and production dirs."
            )
        if not emb_out_res.is_relative_to(emb_root_res) or emb_out_res == emb_root_res or emb_out_res.name.lower() in _FORBIDDEN_ROOT_DIR_NAMES:
            raise EmbeddingConfigError(
                "candidate_embedding_output_dir must be an isolated directory inside embeddings/."
            )
        if (
            not emb_meta_res.is_relative_to(meta_root_res)
            or emb_meta_res == meta_root_res
            or emb_meta_res.name.lower() in _FORBIDDEN_METADATA_LEAF_NAMES
        ):
            raise EmbeddingConfigError(
                "embedding_metadata_dir must be isolated under metadata/embeddings."
            )

        for label, mpath, root in (
            ("chunking_manifest_path", self.chunking_manifest_path, self.source_registry_dir),
            ("calibration_manifest_path", self.calibration_manifest_path, self.source_registry_dir),
            ("embedding_manifest_path", self.embedding_manifest_path, self.candidate_embedding_output_dir),
        ):
            try:
                resolved = resolve_safe_path(mpath, allowed_root=root, allow_absolute=True)
            except SourceConfigError as error:
                raise EmbeddingConfigError(f"Unsafe manifest path for {label}: {error}") from None
            if resolved.suffix.lower() != ".json":
                raise EmbeddingConfigError(f"{label} must point to a .json file.")
