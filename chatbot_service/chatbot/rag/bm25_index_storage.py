"""
NutriCare AI - STEP 12.10 Safe JSON-Only BM25 Index Persistence & Loading.

Zero pickle usage. Enforces manifest SHA256 verification and strict candidate-review
containment before returning parsed corpus statistics and chunk metadata.
"""

from __future__ import annotations

import hmac
import json
from collections.abc import Sequence

from chatbot.rag.bm25_config import (
    BM25_INDEX_FILENAME,
    BM25_MANIFEST_FILENAME,
    BM25_METADATA_FILENAME,
    Bm25Config,
    resolve_bm25_artifact_path,
)
from chatbot.rag.bm25_index_builder import create_bm25_manifest
from chatbot.rag.bm25_schemas import (
    Bm25ChunkRecord,
    Bm25Manifest,
    Bm25SerializedIndex,
)
from chatbot.rag.embedding_storage import _atomic_write_text
from chatbot.rag.organization_verifier import _atomic_write_json
from chatbot.rag.source_validator import compute_file_sha256


class Bm25StorageError(RuntimeError):
    """Raised when BM25 index storage or SHA256 verification fails."""


def save_bm25_index(
    *,
    bm25_data: Bm25SerializedIndex,
    records: Sequence[Bm25ChunkRecord],
    config: Bm25Config | None = None,
    generated_at_utc: str | None = None,
) -> Bm25Manifest:
    """Atomically persist pure JSON BM25 index, metadata JSONL, and manifest."""
    cfg = config if config is not None else Bm25Config()
    rec_tuple = tuple(records)
    if not rec_tuple or bm25_data.corpus_size != len(rec_tuple):
        raise Bm25StorageError("Refusing to store mismatched BM25 index and metadata count.")

    out_dir = cfg.bm25_candidate_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    index_path = resolve_bm25_artifact_path(BM25_INDEX_FILENAME, bm25_dir=out_dir)
    meta_path = resolve_bm25_artifact_path(BM25_METADATA_FILENAME, bm25_dir=out_dir)
    manifest_path = resolve_bm25_artifact_path(BM25_MANIFEST_FILENAME, bm25_dir=out_dir)

    _atomic_write_json(index_path, bm25_data.model_dump(mode="json"))
    jsonl_payload = "\n".join(json.dumps(r.model_dump(mode="json"), ensure_ascii=False) for r in rec_tuple) + "\n"
    _atomic_write_text(meta_path, jsonl_payload)

    index_sha = compute_file_sha256(index_path)
    meta_sha = compute_file_sha256(meta_path)

    manifest = create_bm25_manifest(
        index_path=index_path,
        metadata_path=meta_path,
        bm25_data=bm25_data,
        records=rec_tuple,
        index_sha256=index_sha,
        metadata_sha256=meta_sha,
        config=cfg,
        generated_at_utc=generated_at_utc,
    )
    _atomic_write_json(manifest_path, manifest.model_dump(mode="json"))

    load_and_verify_bm25_index(config=cfg)
    return manifest


def load_and_verify_bm25_index(
    *,
    config: Bm25Config | None = None,
) -> tuple[Bm25SerializedIndex, tuple[Bm25ChunkRecord, ...], Bm25Manifest]:
    """Verify `bm25_manifest.json` sizes & SHA256s before parsing pure JSON index."""
    cfg = config if config is not None else Bm25Config()
    out_dir = cfg.bm25_candidate_dir
    manifest_path = resolve_bm25_artifact_path(BM25_MANIFEST_FILENAME, bm25_dir=out_dir)
    if not manifest_path.is_file():
        raise Bm25StorageError(f"Missing bm25_manifest.json: {manifest_path}")

    try:
        manifest = Bm25Manifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    except Exception as error:
        raise Bm25StorageError(f"Corrupted bm25_manifest.json: {error}") from None

    index_path = resolve_bm25_artifact_path(manifest.index_filename, bm25_dir=out_dir)
    meta_path = resolve_bm25_artifact_path(manifest.metadata_filename, bm25_dir=out_dir)
    if not index_path.is_file() or not meta_path.is_file():
        raise Bm25StorageError("Missing BM25 index JSON or metadata JSONL.")

    idx_size = index_path.stat().st_size
    if idx_size <= 0 or idx_size > cfg.max_index_file_bytes or idx_size != manifest.index_file_size_bytes:
        raise Bm25StorageError(f"BM25 index size validation failed ({idx_size} bytes).")

    if not hmac.compare_digest(compute_file_sha256(index_path), manifest.index_sha256):
        raise Bm25StorageError("BM25 index SHA256 mismatch.")
    if not hmac.compare_digest(compute_file_sha256(meta_path), manifest.metadata_sha256):
        raise Bm25StorageError("BM25 metadata JSONL SHA256 mismatch.")

    bm25_data = Bm25SerializedIndex.model_validate_json(index_path.read_text(encoding="utf-8"))
    if bm25_data.corpus_size != manifest.document_count or bm25_data.vocabulary_size != manifest.vocabulary_size:
        raise Bm25StorageError("Loaded BM25 data mismatch against manifest.")

    lines = [ln for ln in meta_path.read_text(encoding="utf-8").split("\n") if ln.strip()]
    if len(lines) != bm25_data.corpus_size:
        raise Bm25StorageError(f"BM25 metadata count ({len(lines)}) != corpus_size ({bm25_data.corpus_size}).")

    records: list[Bm25ChunkRecord] = []
    for idx, ln in enumerate(lines):
        rec = Bm25ChunkRecord.model_validate_json(ln)
        if rec.doc_index != idx:
            raise Bm25StorageError(f"BM25 doc_index mismatch at {idx}: {rec.doc_index}")
        records.append(rec)

    return bm25_data, tuple(records), manifest
