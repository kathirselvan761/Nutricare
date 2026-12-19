"""
NutriCare AI - Safe Non-Pickle Candidate Embedding Storage & Integrity Verification.

Atomically persists candidate-review embeddings exclusively as:
- `candidate_embeddings.npy` (NumPy binary array saved & loaded with `allow_pickle=False`)
- `candidate_embedding_metadata.jsonl` (row-aligned UTF-8 JSON Lines)
- `embedding_manifest.json` (cryptographic hashes, shapes, model pin, and restrictions)

Rejects pickle formats, enforces candidate-review isolation, prevents partial
output corruption, guarantees idempotency for compatible runs, and blocks silent
overwrite by incompatible model revisions.
"""

from __future__ import annotations

import hmac
import json
import os
import tempfile
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from chatbot.rag.embedding_config import (
    EMBEDDING_MANIFEST_FILENAME,
    EMBEDDING_MATRIX_FILENAME,
    EMBEDDING_METADATA_FILENAME,
    EmbeddingConfig,
    resolve_embedding_artifact_path,
)
from chatbot.rag.embedding_schemas import (
    EmbeddingModelMetadata,
    EmbeddingQualityResult,
    EmbeddingStorageManifest,
    EmbeddingVectorMetadata,
)
from chatbot.rag.embedding_validator import compute_vector_sha256
from chatbot.rag.organization_verifier import _atomic_write_json
from chatbot.rag.source_validator import compute_file_sha256


class EmbeddingStorageError(RuntimeError):
    """Raised when embedding persistence or integrity loading fails."""


def _atomic_write_npy(target_path: Path, array: np.ndarray) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=".tmp_",
        suffix=".npy",
        dir=str(target_path.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            np.save(handle, np.ascontiguousarray(array, dtype=np.float32), allow_pickle=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def _atomic_write_text(target_path: Path, text: str) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=".tmp_",
        suffix=".jsonl",
        dir=str(target_path.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def save_candidate_embeddings(
    *,
    matrix: np.ndarray,
    metadata_rows: Sequence[EmbeddingVectorMetadata],
    quality_result: EmbeddingQualityResult,
    model_info: EmbeddingModelMetadata,
    config: EmbeddingConfig | None = None,
    allow_revision_overwrite: bool = False,
) -> EmbeddingStorageManifest:
    """
    Atomically validate and store `.npy`, `.jsonl`, and `embedding_manifest.json`
    strictly inside `candidate_embedding_output_dir`.
    """
    cfg = config if config is not None else EmbeddingConfig()
    rows = list(metadata_rows)

    if not quality_result.is_valid:
        raise EmbeddingStorageError(
            "Refusing to persist embeddings that failed EmbeddingQualityResult checks: "
            + "; ".join(quality_result.failure_reasons)
        )
    if not rows or matrix.shape != (len(rows), cfg.expected_dimension):
        raise EmbeddingStorageError("Matrix shape does not match metadata_rows for storage.")
    if matrix.dtype != np.float32:
        raise EmbeddingStorageError(f"Expected float32 matrix, got {matrix.dtype}.")

    out_dir = cfg.candidate_embedding_output_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    matrix_path = resolve_embedding_artifact_path(EMBEDDING_MATRIX_FILENAME, embedding_output_dir=out_dir)
    meta_path = resolve_embedding_artifact_path(EMBEDDING_METADATA_FILENAME, embedding_output_dir=out_dir)
    manifest_path = resolve_embedding_artifact_path(EMBEDDING_MANIFEST_FILENAME, embedding_output_dir=out_dir)

    if manifest_path.is_file() and not allow_revision_overwrite:
        try:
            existing = EmbeddingStorageManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
            if (
                existing.model_repository != model_info.model_repository
                or existing.model_revision != model_info.model_revision
            ):
                raise EmbeddingStorageError(
                    f"Existing embedding manifest belongs to revision '{existing.model_revision}'; "
                    "refusing incompatible overwrite without explicit versioned target."
                )
        except EmbeddingStorageError:
            raise
        except Exception:
            pass

    # Stage inside temporary files? Verify serialization before writing final target atomically.
    jsonl_lines = [json.dumps(r.model_dump(mode="json"), ensure_ascii=False) for r in rows]
    jsonl_payload = "\n".join(jsonl_lines) + "\n"

    _atomic_write_npy(matrix_path, matrix)
    _atomic_write_text(meta_path, jsonl_payload)

    matrix_sha = compute_file_sha256(matrix_path)
    meta_sha = compute_file_sha256(meta_path)
    total_bytes = matrix_path.stat().st_size + meta_path.stat().st_size

    restrictions = tuple(
        dict.fromkeys(res for r in rows for res in r.usage_restrictions)
    )
    source_count = len({r.source_id for r in rows})
    cal_count = len({r.recalibrated_chunk_id for r in rows})

    manifest = EmbeddingStorageManifest(
        schema_version=cfg.schema_version,
        generated_at_utc=datetime.now(timezone.utc).isoformat(),
        matrix_filename=matrix_path.name,
        metadata_filename=meta_path.name,
        matrix_shape=(int(matrix.shape[0]), int(matrix.shape[1])),
        matrix_dtype="float32",
        matrix_sha256=matrix_sha,
        metadata_sha256=meta_sha,
        total_storage_bytes=total_bytes,
        model_repository=model_info.model_repository,
        model_revision=model_info.model_revision,
        model_configuration_hash=model_info.model_configuration_hash,
        tokenizer_configuration_hash=model_info.tokenizer_configuration_hash,
        effective_model_seq_length=model_info.sentence_transformer_max_seq_length,
        embedding_dimension=model_info.embedding_dimension,
        vector_count=len(rows),
        source_document_count=source_count,
        calibrated_chunk_count=cal_count,
        normalized=True,
        l2_norm_min=quality_result.min_l2_norm,
        l2_norm_max=quality_result.max_l2_norm,
        clinical_use_allowed=False,
        patient_facing_allowed=False,
        ingestion_allowed=False,
        license_restrictions=restrictions,
    )
    _atomic_write_json(manifest_path, manifest.model_dump(mode="json"))

    # Immediately verify saved artifacts round-trip safely
    load_and_verify_candidate_embeddings(config=cfg)
    return manifest


def load_and_verify_candidate_embeddings(
    *,
    config: EmbeddingConfig | None = None,
) -> tuple[np.ndarray, tuple[EmbeddingVectorMetadata, ...], EmbeddingStorageManifest]:
    """
    Safely load `.npy` (`allow_pickle=False`), `.jsonl`, and `embedding_manifest.json`
    with strict SHA256, row alignment, and non-clinical verification.
    """
    cfg = config if config is not None else EmbeddingConfig()
    out_dir = cfg.candidate_embedding_output_dir
    manifest_path = resolve_embedding_artifact_path(EMBEDDING_MANIFEST_FILENAME, embedding_output_dir=out_dir)
    if not manifest_path.is_file():
        raise EmbeddingStorageError(f"Missing embedding_manifest.json: {manifest_path}")

    try:
        manifest = EmbeddingStorageManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    except Exception as error:
        raise EmbeddingStorageError(f"Corrupted embedding_manifest.json: {error}") from None

    matrix_path = resolve_embedding_artifact_path(manifest.matrix_filename, embedding_output_dir=out_dir)
    meta_path = resolve_embedding_artifact_path(manifest.metadata_filename, embedding_output_dir=out_dir)
    if not matrix_path.is_file() or not meta_path.is_file():
        raise EmbeddingStorageError("Missing candidate embedding matrix or metadata JSONL file.")

    if not hmac.compare_digest(compute_file_sha256(matrix_path), manifest.matrix_sha256):
        raise EmbeddingStorageError("Embedding matrix file SHA256 mismatch.")
    if not hmac.compare_digest(compute_file_sha256(meta_path), manifest.metadata_sha256):
        raise EmbeddingStorageError("Embedding metadata JSONL SHA256 mismatch.")

    try:
        arr = np.load(matrix_path, allow_pickle=False)
    except Exception as error:
        raise EmbeddingStorageError(f"Failed safe NumPy load (allow_pickle=False): {error}") from None

    if not isinstance(arr, np.ndarray) or arr.shape != manifest.matrix_shape or arr.dtype != np.float32:
        raise EmbeddingStorageError(
            f"Loaded array shape/dtype ({getattr(arr, 'shape', None)}, {getattr(arr, 'dtype', None)}) "
            f"!= manifest ({manifest.matrix_shape}, float32)."
        )

    lines = [ln for ln in meta_path.read_text(encoding="utf-8").split("\n") if ln.strip()]
    if len(lines) != arr.shape[0]:
        raise EmbeddingStorageError(
            f"Metadata JSONL line count ({len(lines)}) != embedding matrix rows ({arr.shape[0]})."
        )

    metas: list[EmbeddingVectorMetadata] = []
    for idx, line in enumerate(lines):
        try:
            row_meta = EmbeddingVectorMetadata.model_validate_json(line)
        except Exception as error:
            raise EmbeddingStorageError(f"Corrupted metadata row at line {idx + 1}: {error}") from None
        if row_meta.vector_row_index != idx:
            raise EmbeddingStorageError(f"Row index alignment mismatch at {idx}: {row_meta.vector_row_index}")
        if not hmac.compare_digest(compute_vector_sha256(arr[idx]), row_meta.vector_sha256):
            raise EmbeddingStorageError(f"Per-row vector SHA256 mismatch at row {idx}.")
        metas.append(row_meta)

    return arr, tuple(metas), manifest
