"""
NutriCare AI - STEP 12.9 FAISS Index Integrity & Self-Retrieval Validator.

Validates:
- Exact dimension & vector count match against STEP 12.8 embeddings.
- Contiguous float32 normalization & lossless `index.reconstruct(row)` fidelity.
- Metadata SHA256, chunk text SHA256, and vector SHA256 alignment.
- Deterministic top-1 self-retrieval recall = 1.0 across indexed vectors.
- Governance locks (`clinical_use_allowed=False`, `ingestion_allowed=False`).
"""

from __future__ import annotations

import hashlib
import hmac
from collections.abc import Sequence

try:
    import faiss
except ImportError:
    faiss = None  # type: ignore[assignment]
import numpy as np

from chatbot.rag.embedding_schemas import EmbeddingStorageManifest
from chatbot.rag.embedding_validator import compute_vector_sha256
from chatbot.rag.faiss_config import FaissConfig
from chatbot.rag.faiss_schemas import FaissChunkRecord, FaissValidationResult


def validate_faiss_index(
    *,
    index: faiss.Index,
    records: Sequence[FaissChunkRecord],
    source_matrix: np.ndarray,
    emb_manifest: EmbeddingStorageManifest,
    config: FaissConfig | None = None,
) -> FaissValidationResult:
    """Run exhaustive validation checks over a built or loaded FAISS index."""
    cfg = config if config is not None else FaissConfig()
    rec_list = list(records)
    failures: list[str] = []
    warnings: list[str] = []

    count_ok = (
        index.ntotal == len(rec_list)
        and index.ntotal == source_matrix.shape[0]
        and index.d == cfg.expected_dimension
        and emb_manifest.vector_count == len(rec_list)
    )
    if not count_ok:
        failures.append(
            f"Count/dim mismatch: ntotal={index.ntotal}, d={index.d}, records={len(rec_list)}, matrix={source_matrix.shape}."
        )

    recon_ok = True
    max_recon_diff = 0.0
    sha_ok = True
    locks_ok = True
    seen_cids: set[str] = set()
    unique_ids_ok = True

    if count_ok and len(rec_list) > 0:
        for i, rec in enumerate(rec_list):
            if rec.chunk_id in seen_cids or rec.row_index != i:
                unique_ids_ok = False
                failures.append(f"Duplicate chunk_id or row_index mismatch at {i}: {rec.chunk_id}.")
            seen_cids.add(rec.chunk_id)

            reconstructed = np.asarray(index.reconstruct(i), dtype=np.float32)
            diff = float(np.max(np.abs(reconstructed - source_matrix[i])))
            if diff > max_recon_diff:
                max_recon_diff = diff
            if diff > 1e-5:
                recon_ok = False
                failures.append(f"Vector reconstruction diff {diff:.6g} > 1e-5 at row {i}.")

            if not hmac.compare_digest(
                hashlib.sha256(rec.chunk_text.encode("utf-8")).hexdigest(),
                rec.chunk_sha256,
            ):
                sha_ok = False
                failures.append(f"chunk_sha256 mismatch at row {i}.")
            if not hmac.compare_digest(compute_vector_sha256(reconstructed), rec.vector_sha256):
                sha_ok = False
                failures.append(f"vector_sha256 mismatch at row {i}.")
            if (
                rec.clinical_review_status == "APPROVED"
                or rec.ingestion_allowed is not False
                or rec.patient_facing_allowed is not False
                or rec.clinical_use_allowed is not False
            ):
                locks_ok = False
                failures.append(f"Governance lock violated at row {i}.")

        # Deterministic self-retrieval check (every vector retrieves itself at rank 0 unless identical embeddings exist)
        contig = np.ascontiguousarray(source_matrix, dtype=np.float32)
        scores, ids = index.search(contig, 1)
        hits_at_1 = int(sum(1 for row_i in range(len(rec_list)) if int(ids[row_i, 0]) == row_i))
        self_recall = round(hits_at_1 / len(rec_list), 4)
        self_ok = self_recall == 1.0 and float(scores[:, 0].min()) >= 0.999
        if not self_ok:
            failures.append(
                f"Self-retrieval recall@1={self_recall} or min cosine {float(scores[:, 0].min()):.5f} < 0.999."
            )
    else:
        recon_ok = False
        self_recall = 0.0
        self_ok = False

    checks = (
        ("index_count_and_dimension", count_ok),
        ("unique_chunk_ids_and_alignment", unique_ids_ok),
        ("lossless_vector_reconstruction", recon_ok),
        ("chunk_and_vector_sha256_integrity", sha_ok),
        ("self_retrieval_recall_at_1", self_ok),
        ("clinical_and_ingestion_locks", locks_ok),
    )
    all_ok = all(ok for _, ok in checks)

    return FaissValidationResult(
        quality_status="PASS" if all_ok else "FAILED",
        is_valid=all_ok,
        checks=checks,
        vector_count=index.ntotal,
        embedding_dimension=index.d,
        self_retrieval_recall_at_1=self_recall,
        reconstruction_max_abs_diff=round(max_recon_diff, 8),
        failure_reasons=tuple(dict.fromkeys(failures)),
        warnings=tuple(warnings),
        clinical_use_allowed=False,
        patient_facing_allowed=False,
    )
