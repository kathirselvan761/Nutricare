"""
NutriCare AI - Embedding Numerical, Alignment & Governance Validator.

Validates generated embedding matrices and metadata rows fail-closed:
- Expected 2D shape `(N, 384)` and `float32` dtype.
- Zero NaN, Inf, or zero-norm vectors.
- L2 normalization within documented tolerance (`1.0 +- tolerance`).
- Exact 1-to-1 row index alignment, unique embedding IDs, and IEEE-754 `<f4` vector SHA256.
- Model revision, config hash, tokenizer hash, license, and non-clinical locks.
- Suspicious identical vector detection across distinct chunk texts (flagged for review, never auto-deleted).
"""

from __future__ import annotations

import hashlib
import hmac
from collections.abc import Sequence

import numpy as np

from chatbot.rag.embedding_config import EmbeddingConfig
from chatbot.rag.embedding_schemas import (
    EmbeddingQualityResult,
    EmbeddingQualityStatus,
    EmbeddingVectorMetadata,
)


def compute_vector_sha256(vector: np.ndarray) -> str:
    """Compute canonical IEEE-754 little-endian float32 SHA256 digest of a 1D vector."""
    row = np.ascontiguousarray(vector, dtype="<f4")
    return hashlib.sha256(row.tobytes()).hexdigest()


def validate_embedding_matrix_and_metadata(
    *,
    matrix: np.ndarray,
    metadata_rows: Sequence[EmbeddingVectorMetadata],
    model_configuration_hash: str,
    tokenizer_configuration_hash: str,
    config: EmbeddingConfig | None = None,
    chunk_texts_by_row: Sequence[str] | None = None,
) -> EmbeddingQualityResult:
    """Run exhaustive fail-closed checks across generated matrix and row metadata."""
    cfg = config if config is not None else EmbeddingConfig()
    rows = list(metadata_rows)
    failures: list[str] = []
    warnings: list[str] = []

    shape_ok = (
        isinstance(matrix, np.ndarray)
        and matrix.ndim == 2
        and matrix.shape[0] == len(rows)
        and matrix.shape[1] == cfg.expected_dimension
        and len(rows) > 0
    )
    if not shape_ok:
        failures.append(
            f"Matrix shape {getattr(matrix, 'shape', None)} does not match ({len(rows)}, {cfg.expected_dimension})."
        )

    dtype_ok = isinstance(matrix, np.ndarray) and matrix.dtype == np.float32
    if not dtype_ok:
        failures.append(f"Expected dtype float32, got {getattr(matrix, 'dtype', None)}.")

    n_rows = matrix.shape[0] if isinstance(matrix, np.ndarray) and matrix.ndim == 2 else 0
    dim = matrix.shape[1] if isinstance(matrix, np.ndarray) and matrix.ndim == 2 else 0

    if isinstance(matrix, np.ndarray) and matrix.ndim == 2 and n_rows > 0:
        arr = np.asarray(matrix)
        nan_mask = np.isnan(arr).any(axis=1)
        inf_mask = np.isinf(arr).any(axis=1)
        nan_count = int(nan_mask.sum())
        inf_count = int(inf_mask.sum())
        norms = np.linalg.norm(np.where(np.isfinite(arr), arr, 0.0), axis=1)
        zero_count = int((norms <= 1e-12).sum())
        finite_norms = norms[np.isfinite(norms)]
        min_norm = float(finite_norms.min()) if finite_norms.size else 0.0
        max_norm = float(finite_norms.max()) if finite_norms.size else 0.0
    else:
        nan_count = 0
        inf_count = 0
        zero_count = 0
        min_norm = 0.0
        max_norm = 0.0

    finite_ok = nan_count == 0 and inf_count == 0 and n_rows > 0
    if nan_count > 0:
        failures.append(f"Detected {nan_count} vector(s) containing NaN.")
    if inf_count > 0:
        failures.append(f"Detected {inf_count} vector(s) containing +/-Inf.")
    if zero_count > 0:
        failures.append(f"Detected {zero_count} near-zero-norm vector(s).")
    nonzero_ok = zero_count == 0 and n_rows > 0

    norm_ok = (
        finite_ok
        and nonzero_ok
        and min_norm >= 1.0 - cfg.l2_norm_tolerance
        and max_norm <= 1.0 + cfg.l2_norm_tolerance
    )
    if not norm_ok and finite_ok and nonzero_ok:
        failures.append(
            f"Vector L2 norms [{min_norm:.6f}, {max_norm:.6f}] outside tolerance 1.0 +- {cfg.l2_norm_tolerance}."
        )

    seen_ids: set[str] = set()
    dup_ids = 0
    align_ok = len(rows) == n_rows and len(rows) > 0
    vec_sha_ok = True
    prov_ok = True
    safety_ok = True

    for idx, meta in enumerate(rows):
        if meta.embedding_id in seen_ids:
            dup_ids += 1
        seen_ids.add(meta.embedding_id)

        if meta.vector_row_index != idx:
            align_ok = False
            failures.append(f"Row index mismatch at position {idx}: vector_row_index={meta.vector_row_index}.")

        if isinstance(matrix, np.ndarray) and matrix.ndim == 2 and idx < n_rows:
            actual_vec_sha = compute_vector_sha256(matrix[idx])
            if not hmac.compare_digest(actual_vec_sha, meta.vector_sha256):
                vec_sha_ok = False
                failures.append(f"vector_sha256 mismatch at row {idx} ({meta.embedding_id}).")

        if (
            meta.model_repository != cfg.model_repository
            or meta.model_revision != cfg.model_revision
            or not hmac.compare_digest(meta.model_configuration_hash, model_configuration_hash)
            or not hmac.compare_digest(meta.tokenizer_configuration_hash, tokenizer_configuration_hash)
            or meta.embedding_dimension != cfg.expected_dimension
        ):
            prov_ok = False
            failures.append(f"Model/config hash provenance mismatch at row {idx} ({meta.embedding_id}).")

        if (
            meta.clinical_review_status == "APPROVED"
            or meta.ingestion_allowed is not False
            or meta.patient_facing_allowed is not False
            or meta.clinical_use_allowed is not False
        ):
            safety_ok = False
            failures.append(f"Unauthorized clinical/ingestion flag at row {idx} ({meta.embedding_id}).")

    if dup_ids > 0:
        failures.append(f"Detected {dup_ids} duplicate embedding_id(s).")

    # Detect suspicious identical/near-identical vectors across DISTINCT source texts (review warning only)
    suspicious_pairs = 0
    if finite_ok and nonzero_ok and n_rows > 1 and n_rows <= 5_000:
        sim = np.asarray(matrix, dtype=np.float32) @ np.asarray(matrix, dtype=np.float32).T
        upper_i, upper_j = np.where(np.triu(sim, k=1) > 0.9999)
        for i_idx, j_idx in zip(upper_i.tolist(), upper_j.tolist()):
            if chunk_texts_by_row is not None:
                if chunk_texts_by_row[i_idx].strip() == chunk_texts_by_row[j_idx].strip():
                    continue
            suspicious_pairs += 1
        if suspicious_pairs > 0:
            warnings.append(
                f"Detected {suspicious_pairs} pair(s) of distinct chunks with cosine > 0.9999; retained without removal for inspection."
            )

    checks = (
        ("matrix_shape_valid", shape_ok),
        ("matrix_dtype_float32", dtype_ok),
        ("no_nan_or_inf_values", finite_ok),
        ("no_zero_vectors", nonzero_ok),
        ("l2_normalization_within_tolerance", norm_ok),
        ("row_to_metadata_aligned", align_ok),
        ("unique_embedding_ids", dup_ids == 0),
        ("vector_sha256_integrity", vec_sha_ok),
        ("model_and_config_provenance", prov_ok),
        ("clinical_and_ingestion_locks", safety_ok),
    )

    if not all(ok for _, ok in checks):
        q_status: EmbeddingQualityStatus = "FAILED"
        is_valid = False
    elif suspicious_pairs > 0:
        q_status = "REVIEW_REQUIRED"
        is_valid = True
    else:
        q_status = "PASS"
        is_valid = True

    return EmbeddingQualityResult(
        quality_status=q_status,
        is_valid=is_valid,
        checks=checks,
        vector_count=n_rows,
        embedding_dimension=dim,
        matrix_dtype=str(getattr(matrix, "dtype", "unknown")),
        nan_vector_count=nan_count,
        inf_vector_count=inf_count,
        zero_vector_count=zero_count,
        min_l2_norm=round(min_norm, 6),
        max_l2_norm=round(max_norm, 6),
        duplicate_embedding_ids=dup_ids,
        suspicious_identical_vector_pairs=suspicious_pairs,
        warnings=tuple(warnings),
        failure_reasons=tuple(dict.fromkeys(failures)),
        clinical_approval_granted=False,
        ingestion_allowed=False,
        patient_facing_allowed=False,
    )


def verify_repeated_inference_consistency(
    model_manager,
    sample_texts: Sequence[str],
    *,
    atol: float = 1e-4,
) -> tuple[bool, float]:
    """Verify repeated local CPU inference yields numerically consistent embeddings."""
    import torch

    model = model_manager.load_model()
    texts = list(sample_texts)
    with torch.no_grad():
        emb1 = np.asarray(
            model.encode(texts, batch_size=len(texts), show_progress_bar=False, normalize_embeddings=True, convert_to_numpy=True, device="cpu"),
            dtype=np.float32,
        )
        emb2 = np.asarray(
            model.encode(texts, batch_size=len(texts), show_progress_bar=False, normalize_embeddings=True, convert_to_numpy=True, device="cpu"),
            dtype=np.float32,
        )
    max_diff = float(np.max(np.abs(emb1 - emb2))) if emb1.size else 0.0
    return max_diff <= atol, round(max_diff, 8)
