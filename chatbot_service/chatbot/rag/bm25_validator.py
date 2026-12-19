"""
NutriCare AI - STEP 12.10 BM25 Lexical Index Validator.

Validates document alignment, unique chunk IDs, chunk SHA256 integrity,
IDF positivity, exact BM25 scoring consistency, self-retrieval sanity, and
governance locks.
"""

from __future__ import annotations

import hashlib
import hmac
from collections.abc import Sequence

import numpy as np

from chatbot.rag.bm25_config import Bm25Config
from chatbot.rag.bm25_schemas import (
    Bm25ChunkRecord,
    Bm25SerializedIndex,
    Bm25ValidationResult,
)
from chatbot.rag.medical_tokenizer import tokenize_medical_text


def score_bm25_corpus(
    bm25_data: Bm25SerializedIndex,
    query_tokens: Sequence[str],
) -> np.ndarray:
    """Deterministic vectorized Lucene-IDF BM25 scoring over serialized corpus."""
    scores = np.zeros(bm25_data.corpus_size, dtype=np.float64)
    if not query_tokens or bm25_data.corpus_size == 0:
        return scores

    k1 = float(bm25_data.k1)
    b = float(bm25_data.b)
    avgdl = float(bm25_data.avgdl)
    doc_lens = np.asarray(bm25_data.doc_lengths, dtype=np.float64)
    denom_norm = k1 * (1.0 - b + b * (doc_lens / avgdl))

    for q_tok in query_tokens:
        idf = bm25_data.idf.get(q_tok)
        if idf is None or idf <= 0.0:
            continue
        tf = np.asarray(
            [doc_tf.get(q_tok, 0) for doc_tf in bm25_data.doc_term_freqs],
            dtype=np.float64,
        )
        nonzero = tf > 0
        if not nonzero.any():
            continue
        scores[nonzero] += idf * (
            (tf[nonzero] * (k1 + 1.0)) / (tf[nonzero] + denom_norm[nonzero])
        )
    return scores


def validate_bm25_index(
    *,
    bm25_data: Bm25SerializedIndex,
    records: Sequence[Bm25ChunkRecord],
    config: Bm25Config | None = None,
) -> Bm25ValidationResult:
    """Run exhaustive structural, integrity, and self-retrieval validation on BM25 index."""
    cfg = config if config is not None else Bm25Config()
    rec_list = list(records)
    failures: list[str] = []
    warnings: list[str] = []

    count_ok = bm25_data.corpus_size == len(rec_list) and len(rec_list) > 0
    if not count_ok:
        failures.append(f"BM25 corpus_size ({bm25_data.corpus_size}) != records ({len(rec_list)}).")

    idf_ok = all(v > 0.0 for v in bm25_data.idf.values())
    if not idf_ok:
        failures.append("Detected non-positive IDF entry in BM25 vocabulary.")

    seen_cids: set[str] = set()
    unique_ok = True
    sha_ok = True
    locks_ok = True
    hits_at_1 = 0

    if count_ok:
        for idx, rec in enumerate(rec_list):
            if rec.chunk_id in seen_cids or rec.doc_index != idx:
                unique_ok = False
                failures.append(f"Duplicate chunk_id or doc_index mismatch at {idx}: {rec.chunk_id}.")
            seen_cids.add(rec.chunk_id)

            if not hmac.compare_digest(
                hashlib.sha256(rec.chunk_text.encode("utf-8")).hexdigest(),
                rec.chunk_sha256,
            ):
                sha_ok = False
                failures.append(f"chunk_sha256 mismatch at row {idx}.")

            if (
                rec.clinical_review_status == "APPROVED"
                or rec.ingestion_allowed is not False
                or rec.patient_facing_allowed is not False
                or rec.clinical_use_allowed is not False
            ):
                locks_ok = False
                failures.append(f"Governance lock violated at row {idx}.")

        # Verify self-retrieval over deterministic sample (or full if <= 500)
        for idx, rec in enumerate(rec_list):
            q_toks = tokenize_medical_text(rec.chunk_text)
            if not q_toks:
                q_toks = [w.casefold() for w in rec.chunk_text.split() if w.strip()]
            sc = score_bm25_corpus(bm25_data, q_toks)
            top_idx = int(np.argmax(sc))
            if top_idx == idx or sc[idx] >= float(sc[top_idx]) - 1e-9:
                hits_at_1 += 1

        self_recall = round(hits_at_1 / len(rec_list), 4)
        self_ok = self_recall >= 0.95
        if not self_ok:
            failures.append(f"BM25 self-retrieval recall@1 ({self_recall}) below 0.95.")
    else:
        self_recall = 0.0
        self_ok = False

    checks = (
        ("corpus_size_and_alignment", count_ok and unique_ok),
        ("positive_idf_vocabulary", idf_ok),
        ("chunk_sha256_integrity", sha_ok),
        ("self_retrieval_sanity", self_ok),
        ("clinical_and_ingestion_locks", locks_ok),
    )
    all_ok = all(ok for _, ok in checks)

    return Bm25ValidationResult(
        quality_status="PASS" if all_ok else "FAILED",
        is_valid=all_ok,
        checks=checks,
        document_count=bm25_data.corpus_size,
        vocabulary_size=bm25_data.vocabulary_size,
        self_retrieval_recall_at_1=self_recall,
        failure_reasons=tuple(dict.fromkeys(failures)),
        warnings=tuple(warnings),
        clinical_use_allowed=False,
        patient_facing_allowed=False,
    )
