"""
NutriCare AI - STEP 12.11 Deterministic Reciprocal Rank Fusion (RRF).
"""

from __future__ import annotations

from collections.abc import Sequence

from chatbot.rag.faiss_schemas import SemanticSearchHit
from chatbot.rag.bm25_schemas import LexicalSearchHit


def reciprocal_rank_fusion(
    *,
    semantic_hits: Sequence[SemanticSearchHit],
    lexical_hits: Sequence[LexicalSearchHit],
    rrf_k: int = 60,
    semantic_weight: float = 1.0,
    lexical_weight: float = 1.0,
) -> list[tuple[str, float, float, float, SemanticSearchHit | None, LexicalSearchHit | None]]:
    """
    Fuse semantic & lexical ranked lists using Reciprocal Rank Fusion:
        RRF(d) = w_sem / (k + rank_sem(d)) + w_lex / (k + rank_lex(d))

    Deduplicates strictly on `chunk_id` and breaks exact ties deterministically by
    `(-round(fusion, 10), -semantic_score, -lexical_score, chunk_id)`.
    """
    merged: dict[str, dict] = {}

    for hit in semantic_hits:
        entry = merged.setdefault(
            hit.chunk_id,
            {
                "sem_score": 0.0,
                "lex_score": 0.0,
                "fusion": 0.0,
                "sem_hit": None,
                "lex_hit": None,
            },
        )
        # Keep highest rank (lowest rank int) if somehow duplicated upstream
        if entry["sem_hit"] is None or hit.rank < entry["sem_hit"].rank:
            entry["sem_hit"] = hit
            entry["sem_score"] = float(hit.score)

    for hit in lexical_hits:
        entry = merged.setdefault(
            hit.chunk_id,
            {
                "sem_score": 0.0,
                "lex_score": 0.0,
                "fusion": 0.0,
                "sem_hit": None,
                "lex_hit": None,
            },
        )
        if entry["lex_hit"] is None or hit.rank < entry["lex_hit"].rank:
            entry["lex_hit"] = hit
            entry["lex_score"] = float(hit.score)

    fused: list[tuple[str, float, float, float, SemanticSearchHit | None, LexicalSearchHit | None]] = []
    for cid, d in merged.items():
        score = 0.0
        if d["sem_hit"] is not None and semantic_weight > 0.0:
            score += float(semantic_weight) / (rrf_k + d["sem_hit"].rank)
        if d["lex_hit"] is not None and lexical_weight > 0.0:
            score += float(lexical_weight) / (rrf_k + d["lex_hit"].rank)
        fused.append((
            cid,
            round(score, 10),
            float(d["sem_score"]),
            float(d["lex_score"]),
            d["sem_hit"],
            d["lex_hit"],
        ))

    fused.sort(key=lambda item: (-item[1], -round(item[2], 6), -round(item[3], 6), item[0]))
    return fused
