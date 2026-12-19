"""
NutriCare AI - STEP 12.10 BM25 Lexical Index Builder.

Constructs a deterministic Lucene/BM25-IDF lexical index strictly from verified
calibrated candidate chunks under `chunks/embedding_calibrated_candidate_review/`.
Zero pickle artifacts.
"""

from __future__ import annotations

import math
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from chatbot.rag.bm25_config import (
    BM25_INDEX_FILENAME,
    BM25_METADATA_FILENAME,
    Bm25Config,
)
from chatbot.rag.bm25_schemas import (
    Bm25ChunkRecord,
    Bm25Manifest,
    Bm25SerializedIndex,
)
from chatbot.rag.faiss_index_builder import load_recalibrated_chunks_by_id
from chatbot.rag.medical_tokenizer import tokenize_medical_text


class Bm25BuildError(RuntimeError):
    """Raised when BM25 index construction fails integrity or corpus checks."""


def compute_lucene_idf(corpus_size: int, df: int) -> float:
    """Strictly positive Lucene BM25 IDF avoiding zero/negative collapse on small corpora."""
    return math.log(1.0 + (corpus_size - df + 0.5) / (df + 0.5))


def build_bm25_index_and_records(
    *,
    bm25_config: Bm25Config | None = None,
) -> tuple[Bm25SerializedIndex, tuple[Bm25ChunkRecord, ...]]:
    """
    Build verified JSON-serializable BM25 corpus structures over all PASS
    calibrated candidate chunks (preserving exact deterministic ordering).
    """
    cfg = bm25_config if bm25_config is not None else Bm25Config()
    recal_by_id = load_recalibrated_chunks_by_id(cfg.recalibrated_chunk_dir)

    pass_chunks = sorted(
        (rc for rc in recal_by_id.values() if rc.quality_status == "PASS"),
        key=lambda c: (c.source_id, c.chunk_index, c.recalibrated_chunk_id),
    )
    if not pass_chunks:
        raise Bm25BuildError("Zero PASS calibrated chunks available for BM25 indexing.")

    records: list[Bm25ChunkRecord] = []
    doc_lengths: list[int] = []
    doc_term_freqs: list[dict[str, int]] = []
    df_counts: Counter[str] = Counter()

    for idx, rc in enumerate(pass_chunks):
        tokens = tokenize_medical_text(rc.chunk_text)
        if not tokens:
            # Fallback to raw stripped word tokens if alphanumeric pattern yields empty
            tokens = [w.casefold() for w in rc.chunk_text.split() if w.strip()]
        if not tokens:
            raise Bm25BuildError(f"Empty token stream produced for '{rc.recalibrated_chunk_id}'.")

        tf = Counter(tokens)
        doc_lengths.append(len(tokens))
        doc_term_freqs.append(dict(sorted(tf.items())))
        for term in tf:
            df_counts[term] += 1

        records.append(
            Bm25ChunkRecord(
                doc_index=idx,
                chunk_id=rc.recalibrated_chunk_id,
                parent_chunk_id=rc.parent_chunk_id,
                source_id=rc.source_id,
                organization_id=rc.organization_id,
                document_title=rc.document_title,
                source_url=rc.source_url,
                section_id=rc.section_id,
                heading_path=rc.heading_path,
                original_block_ids=rc.original_block_ids,
                original_source_locations=rc.original_source_locations,
                language=rc.language,
                medical_domains=rc.medical_domains,
                token_count=len(tokens),
                chunk_text=rc.chunk_text,
                chunk_sha256=rc.recalibrated_chunk_sha256,
                raw_file_sha256=rc.raw_file_sha256,
                extracted_document_sha256=rc.extracted_document_sha256,
                license_status=rc.license_status,
                license_reference=rc.license_reference or "",
                attribution_requirements=rc.attribution_requirements,
                usage_restrictions=rc.usage_restrictions,
                refresh_requirements=rc.refresh_requirements,
                clinical_review_status=rc.clinical_review_status,
                ingestion_allowed=False,
                patient_facing_allowed=False,
                clinical_use_allowed=False,
            )
        )

    n_docs = len(records)
    avgdl = sum(doc_lengths) / n_docs
    idf_map = {
        term: round(compute_lucene_idf(n_docs, df), 10)
        for term, df in sorted(df_counts.items())
    }

    bm25_data = Bm25SerializedIndex(
        schema_version=cfg.schema_version,
        index_version=cfg.index_version,
        tokenizer_version=cfg.tokenizer_version,
        k1=float(cfg.k1),
        b=float(cfg.b),
        corpus_size=n_docs,
        avgdl=avgdl,
        vocabulary_size=len(idf_map),
        doc_lengths=tuple(doc_lengths),
        idf=idf_map,
        doc_term_freqs=tuple(doc_term_freqs),
    )
    return bm25_data, tuple(records)


def create_bm25_manifest(
    *,
    index_path: Path,
    metadata_path: Path,
    bm25_data: Bm25SerializedIndex,
    records: tuple[Bm25ChunkRecord, ...],
    index_sha256: str,
    metadata_sha256: str,
    config: Bm25Config,
    generated_at_utc: str | None = None,
) -> Bm25Manifest:
    """Create immutable manifest tracking non-pickle BM25 JSON & JSONL files."""
    return Bm25Manifest(
        schema_version=config.schema_version,
        index_version=config.index_version,
        tokenizer_version=config.tokenizer_version,
        generated_at_utc=generated_at_utc or datetime.now(timezone.utc).isoformat(),
        index_filename=BM25_INDEX_FILENAME,
        metadata_filename=BM25_METADATA_FILENAME,
        index_sha256=index_sha256,
        metadata_sha256=metadata_sha256,
        index_file_size_bytes=index_path.stat().st_size,
        metadata_file_size_bytes=metadata_path.stat().st_size,
        document_count=len(records),
        source_document_count=len({r.source_id for r in records}),
        vocabulary_size=bm25_data.vocabulary_size,
        avgdl=bm25_data.avgdl,
        k1=bm25_data.k1,
        b=bm25_data.b,
        serialization_format="json_no_pickle",
        candidate_review_only=True,
        clinical_use_allowed=False,
        patient_facing_allowed=False,
        ingestion_allowed=False,
    )
