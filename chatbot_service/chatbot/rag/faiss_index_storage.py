"""
NutriCare AI - STEP 12.9 Safe FAISS Index Persistence & Verified Loading.

Uses atomic write-and-replace and strict manifest SHA256 verification before
calling `faiss.read_index(...)`, refusing untrusted/unverified binaries, size
anomalies, pickle files, and unaligned metadata rows.
"""

from __future__ import annotations

import hmac
import json
import os
import tempfile
from collections.abc import Sequence
from pathlib import Path

try:
    import faiss
except ImportError:
    faiss = None  # type: ignore[assignment]

from chatbot.rag.embedding_schemas import EmbeddingStorageManifest
from chatbot.rag.embedding_storage import _atomic_write_text
from chatbot.rag.faiss_config import (
    FAISS_INDEX_FILENAME,
    FAISS_MANIFEST_FILENAME,
    FAISS_METADATA_FILENAME,
    FaissConfig,
    resolve_faiss_artifact_path,
)
from chatbot.rag.faiss_index_builder import create_faiss_manifest
from chatbot.rag.faiss_schemas import FaissChunkRecord, FaissManifest
from chatbot.rag.organization_verifier import _atomic_write_json
from chatbot.rag.source_validator import compute_file_sha256


class FaissStorageError(RuntimeError):
    """Raised when FAISS persistence or cryptographic manifest verification fails."""


def _atomic_write_faiss_index(target_path: Path, index: faiss.Index) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=".tmp_",
        suffix=".index",
        dir=str(target_path.parent),
    )
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        faiss.write_index(index, str(tmp_path))
        os.replace(tmp_path, target_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def save_faiss_index(
    *,
    index: faiss.Index,
    records: Sequence[FaissChunkRecord],
    emb_manifest: EmbeddingStorageManifest,
    config: FaissConfig | None = None,
    generated_at_utc: str | None = None,
) -> FaissManifest:
    """Persist FAISS index, row-aligned JSONL metadata, and verified manifest atomically."""
    cfg = config if config is not None else FaissConfig()
    rec_tuple = tuple(records)
    if not rec_tuple or index.ntotal != len(rec_tuple):
        raise FaissStorageError(
            f"Refusing to persist inconsistent FAISS index (ntotal={index.ntotal}, records={len(rec_tuple)})."
        )

    out_dir = cfg.faiss_candidate_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    index_path = resolve_faiss_artifact_path(FAISS_INDEX_FILENAME, faiss_dir=out_dir)
    meta_path = resolve_faiss_artifact_path(FAISS_METADATA_FILENAME, faiss_dir=out_dir)
    manifest_path = resolve_faiss_artifact_path(FAISS_MANIFEST_FILENAME, faiss_dir=out_dir)

    jsonl_payload = "\n".join(json.dumps(r.model_dump(mode="json"), ensure_ascii=False) for r in rec_tuple) + "\n"
    _atomic_write_faiss_index(index_path, index)
    _atomic_write_text(meta_path, jsonl_payload)

    index_sha = compute_file_sha256(index_path)
    meta_sha = compute_file_sha256(meta_path)

    manifest = create_faiss_manifest(
        index_path=index_path,
        metadata_path=meta_path,
        records=rec_tuple,
        emb_manifest=emb_manifest,
        index_sha256=index_sha,
        metadata_sha256=meta_sha,
        config=cfg,
        generated_at_utc=generated_at_utc,
    )
    _atomic_write_json(manifest_path, manifest.model_dump(mode="json"))

    # Verify round-trip load immediately
    load_and_verify_faiss_index(config=cfg)
    return manifest


def load_and_verify_faiss_index(
    *,
    config: FaissConfig | None = None,
) -> tuple[faiss.Index, tuple[FaissChunkRecord, ...], FaissManifest]:
    """
    Fail-closed verified loader: checks `faiss_manifest.json`, verifies exact
    file sizes and SHA256 digests BEFORE invoking `faiss.read_index(...)`, and
    validates 1-to-1 metadata row alignment.
    """
    cfg = config if config is not None else FaissConfig()
    out_dir = cfg.faiss_candidate_dir
    manifest_path = resolve_faiss_artifact_path(FAISS_MANIFEST_FILENAME, faiss_dir=out_dir)
    if not manifest_path.is_file():
        raise FaissStorageError(f"Missing faiss_manifest.json: {manifest_path}")

    try:
        manifest = FaissManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    except Exception as error:
        raise FaissStorageError(f"Corrupted faiss_manifest.json: {error}") from None

    if manifest.index_type != cfg.index_type or manifest.embedding_dimension != cfg.expected_dimension:
        raise FaissStorageError("FAISS manifest type or dimension mismatch.")
    if manifest.model_revision != cfg.model_revision or manifest.model_repository != cfg.model_repository:
        raise FaissStorageError("FAISS manifest model pin mismatch.")

    index_path = resolve_faiss_artifact_path(manifest.index_filename, faiss_dir=out_dir)
    meta_path = resolve_faiss_artifact_path(manifest.metadata_filename, faiss_dir=out_dir)

    if not index_path.is_file() or not meta_path.is_file():
        raise FaissStorageError("Missing FAISS binary index or metadata JSONL file.")
    if index_path.is_symlink() or meta_path.is_symlink():
        raise FaissStorageError("Symlinks are prohibited for FAISS artifacts.")

    idx_size = index_path.stat().st_size
    if idx_size <= 0 or idx_size > cfg.max_index_file_bytes or idx_size != manifest.index_file_size_bytes:
        raise FaissStorageError(f"FAISS index file size validation failed ({idx_size} bytes).")

    if not hmac.compare_digest(compute_file_sha256(index_path), manifest.index_sha256):
        raise FaissStorageError("Refusing to load untrusted/tampered FAISS index: SHA256 mismatch.")
    if not hmac.compare_digest(compute_file_sha256(meta_path), manifest.metadata_sha256):
        raise FaissStorageError("FAISS metadata JSONL SHA256 mismatch.")

    try:
        index = faiss.read_index(str(index_path))
    except Exception as error:
        raise FaissStorageError(f"faiss.read_index failed: {error}") from None

    if index.d != cfg.expected_dimension or index.ntotal != manifest.vector_count:
        raise FaissStorageError(
            f"Loaded FAISS dimension/ntotal ({index.d}, {index.ntotal}) != manifest ({cfg.expected_dimension}, {manifest.vector_count})."
        )

    lines = [ln for ln in meta_path.read_text(encoding="utf-8").split("\n") if ln.strip()]
    if len(lines) != index.ntotal:
        raise FaissStorageError(f"Metadata rows ({len(lines)}) != FAISS ntotal ({index.ntotal}).")

    records: list[FaissChunkRecord] = []
    for idx, line in enumerate(lines):
        rec = FaissChunkRecord.model_validate_json(line)
        if rec.row_index != idx:
            raise FaissStorageError(f"FAISS metadata row alignment error at {idx}: {rec.row_index}.")
        records.append(rec)

    return index, tuple(records), manifest
