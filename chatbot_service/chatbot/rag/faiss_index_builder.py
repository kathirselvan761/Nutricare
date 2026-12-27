"""
NutriCare AI - STEP 12.9 FAISS Index Builder.

Verifies STEP 12.8 candidate embeddings (SHA256, shape, float32, L2 normalization),
resolves matching recalibrated candidate chunk texts cleanly, and constructs a
deterministic FAISS `IndexFlatIP` index preserving exact row-to-chunk alignment.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from chatbot.rag.embedding_config import EmbeddingConfig
from chatbot.rag.embedding_schemas import EmbeddingStorageManifest, RecalibratedMedicalChunk
from chatbot.rag.embedding_storage import load_and_verify_candidate_embeddings
from chatbot.rag.faiss_config import (
    FAISS_INDEX_FILENAME,
    FAISS_METADATA_FILENAME,
    FaissConfig,
)
from chatbot.rag.faiss_schemas import FaissChunkRecord, FaissManifest
from chatbot.rag.source_config import resolve_safe_path


class FaissBuildError(RuntimeError):
    """Raised when FAISS index building fails integrity or alignment checks."""


def load_recalibrated_chunks_by_id(
    recalibrated_dir: Path,
) -> dict[str, RecalibratedMedicalChunk]:
    """Load and SHA256-verify all calibrated candidate chunks from disk."""
    if not recalibrated_dir.is_dir():
        raise FaissBuildError(f"Recalibrated chunk directory missing: {recalibrated_dir}")

    chunks_by_id: dict[str, RecalibratedMedicalChunk] = {}
    for jpath in sorted(recalibrated_dir.glob("*.json")):
        resolved = resolve_safe_path(jpath.name, allowed_root=recalibrated_dir, allow_absolute=False)
        payload = json.loads(resolved.read_text(encoding="utf-8"))
        for raw_ch in payload.get("chunks", ()):
            ch = RecalibratedMedicalChunk(**raw_ch)
            actual_sha = hashlib.sha256(ch.chunk_text.encode("utf-8")).hexdigest()
            if not hmac.compare_digest(actual_sha, ch.recalibrated_chunk_sha256):
                raise FaissBuildError(
                    f"recalibrated_chunk_sha256 mismatch on '{ch.recalibrated_chunk_id}'."
                )
            if ch.recalibrated_chunk_id in chunks_by_id:
                raise FaissBuildError(f"Duplicate recalibrated_chunk_id '{ch.recalibrated_chunk_id}'.")
            chunks_by_id[ch.recalibrated_chunk_id] = ch

    return chunks_by_id


def build_faiss_index_and_records(
    *,
    embedding_config: EmbeddingConfig | None = None,
    faiss_config: FaissConfig | None = None,
) -> tuple[faiss.Index, tuple[FaissChunkRecord, ...], np.ndarray, EmbeddingStorageManifest]:
    """
    Construct `faiss.IndexFlatIP` from verified STEP 12.8 candidate artifacts.

    Returns `(index, chunk_records, matrix_float32, embedding_manifest)`.
    """
    import faiss

    fcfg = faiss_config if faiss_config is not None else FaissConfig()
    ecfg = (
        embedding_config
        if embedding_config is not None
        else EmbeddingConfig(
            medical_kb_dir=fcfg.medical_kb_dir,
            source_registry_dir=fcfg.source_registry_dir,
            candidate_chunk_dir=fcfg.medical_kb_dir / "chunks" / "candidate_review",
            recalibrated_chunk_dir=fcfg.recalibrated_chunk_dir,
            chunking_manifest_path=fcfg.source_registry_dir / "chunking_manifest.json",
            calibration_manifest_path=fcfg.source_registry_dir / "embedding_chunk_calibration_manifest.json",
            candidate_embeddings_root_dir=fcfg.embedding_manifest_path.parent.parent,
            candidate_embedding_output_dir=fcfg.embedding_manifest_path.parent,
            metadata_dir=fcfg.medical_kb_dir / "metadata",
            embedding_metadata_dir=fcfg.medical_kb_dir / "metadata" / "embeddings",
            embedding_manifest_path=fcfg.embedding_manifest_path,
        )
    )

    matrix, vec_metas, emb_manifest = load_and_verify_candidate_embeddings(config=ecfg)
    if matrix.ndim != 2 or matrix.shape[1] != fcfg.expected_dimension or matrix.shape[0] == 0:
        raise FaissBuildError(f"Invalid embedding matrix shape for FAISS: {matrix.shape}")
    if matrix.dtype != np.float32:
        raise FaissBuildError(f"FAISS requires float32 matrix, got {matrix.dtype}.")

    norms = np.linalg.norm(matrix, axis=1)
    if (
        np.isnan(matrix).any()
        or np.isinf(matrix).any()
        or float(norms.min()) < 1.0 - fcfg.l2_norm_tolerance
        or float(norms.max()) > 1.0 + fcfg.l2_norm_tolerance
    ):
        raise FaissBuildError(
            f"Candidate vectors failed finite or L2 normalization checks (norms [{norms.min():.6f}, {norms.max():.6f}])."
        )

    recal_by_id = load_recalibrated_chunks_by_id(fcfg.recalibrated_chunk_dir)
    records: list[FaissChunkRecord] = []

    for idx, vm in enumerate(vec_metas):
        if vm.vector_row_index != idx:
            raise FaissBuildError(f"Row alignment broken at index {idx}: {vm.vector_row_index}")
        rc = recal_by_id.get(vm.recalibrated_chunk_id)
        if rc is None:
            raise FaissBuildError(
                f"Missing recalibrated chunk '{vm.recalibrated_chunk_id}' referenced by embedding row {idx}."
            )
        if not hmac.compare_digest(rc.recalibrated_chunk_sha256, vm.recalibrated_chunk_sha256):
            raise FaissBuildError(f"Chunk SHA256 mismatch at embedding row {idx}.")
        if rc.quality_status != "PASS":
            raise FaissBuildError(f"Non-PASS chunk '{rc.recalibrated_chunk_id}' cannot be indexed.")

        records.append(
            FaissChunkRecord(
                row_index=idx,
                embedding_id=vm.embedding_id,
                chunk_id=rc.recalibrated_chunk_id,
                parent_chunk_id=rc.parent_chunk_id,
                source_id=vm.source_id,
                organization_id=vm.organization_id,
                document_title=vm.document_title,
                source_url=vm.source_url,
                section_id=rc.section_id,
                heading_path=vm.heading_path,
                original_block_ids=vm.original_block_ids,
                original_source_locations=vm.original_source_locations,
                language=vm.language,
                medical_domains=vm.medical_domains,
                exact_token_count=vm.exact_token_count,
                chunk_text=rc.chunk_text,
                chunk_sha256=rc.recalibrated_chunk_sha256,
                raw_file_sha256=vm.raw_file_sha256,
                extracted_document_sha256=vm.extracted_document_sha256,
                vector_sha256=vm.vector_sha256,
                license_status=vm.license_status,
                license_reference=vm.license_reference or "",
                attribution_requirements=vm.attribution_requirements,
                usage_restrictions=vm.usage_restrictions,
                refresh_requirements=vm.refresh_requirements,
                clinical_review_status=vm.clinical_review_status,
                ingestion_allowed=False,
                patient_facing_allowed=False,
                clinical_use_allowed=False,
            )
        )

    contig = np.ascontiguousarray(matrix, dtype=np.float32)
    index = faiss.IndexFlatIP(fcfg.expected_dimension)
    index.add(contig)
    if index.ntotal != len(records):
        raise FaissBuildError(f"FAISS ntotal ({index.ntotal}) != record count ({len(records)}).")

    return index, tuple(records), contig, emb_manifest


def create_faiss_manifest(
    *,
    index_path: Path,
    metadata_path: Path,
    records: tuple[FaissChunkRecord, ...],
    emb_manifest: EmbeddingStorageManifest,
    index_sha256: str,
    metadata_sha256: str,
    config: FaissConfig,
    generated_at_utc: str | None = None,
) -> FaissManifest:
    """Build immutable FaissManifest tying FAISS binary/JSONL back to STEP 12.8 hashes."""
    return FaissManifest(
        schema_version=config.schema_version,
        index_version=config.index_version,
        index_type=config.index_type,
        metric=config.metric,
        generated_at_utc=generated_at_utc or datetime.now(timezone.utc).isoformat(),
        index_filename=FAISS_INDEX_FILENAME,
        metadata_filename=FAISS_METADATA_FILENAME,
        index_sha256=index_sha256,
        metadata_sha256=metadata_sha256,
        index_file_size_bytes=index_path.stat().st_size,
        metadata_file_size_bytes=metadata_path.stat().st_size,
        embedding_matrix_sha256=emb_manifest.matrix_sha256,
        embedding_metadata_sha256=emb_manifest.metadata_sha256,
        model_repository=emb_manifest.model_repository,
        model_revision=emb_manifest.model_revision,
        model_configuration_hash=emb_manifest.model_configuration_hash,
        tokenizer_configuration_hash=emb_manifest.tokenizer_configuration_hash,
        vector_count=len(records),
        embedding_dimension=config.expected_dimension,
        source_document_count=len({r.source_id for r in records}),
        candidate_review_only=True,
        clinical_use_allowed=False,
        patient_facing_allowed=False,
        ingestion_allowed=False,
    )
