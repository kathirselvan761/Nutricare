"""
NutriCare AI - STEP 12.11 Post-Retrieval Hybrid Response Validator.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from chatbot.rag.hybrid_schemas import HybridSearchHit, HybridValidationResult


def validate_hybrid_results(
    hits: Sequence[HybridSearchHit],
    *,
    mode: Literal["candidate_research", "production"],
) -> HybridValidationResult:
    """Verify uniqueness, provenance, non-production lock, and license inheritance on final hits."""
    failures: list[str] = []
    warnings: list[str] = []
    seen_cids: set[str] = set()

    unique_ok = True
    prov_ok = True
    safety_ok = True
    rank_ok = True

    if mode == "production" and any(not h.production_eligibility for h in hits):
        safety_ok = False
        failures.append("Unapproved candidate hit leaked into production retrieval response.")

    for expected_rank, hit in enumerate(hits, start=1):
        if hit.retrieval_rank != expected_rank:
            rank_ok = False
            failures.append(f"Non-sequential retrieval_rank {hit.retrieval_rank} at position {expected_rank}.")
        if hit.chunk_id in seen_cids:
            unique_ok = False
            failures.append(f"Duplicate chunk_id '{hit.chunk_id}' in hybrid results.")
        seen_cids.add(hit.chunk_id)

        if (
            not hit.source_url
            or not hit.retrieved_content.strip()
            or not hit.original_block_ids
            or not hit.original_source_locations
            or not hit.license_reference
        ):
            prov_ok = False
            failures.append(f"Incomplete provenance/license on '{hit.chunk_id}'.")

        if hit.source_freshness_status == "STALE":
            safety_ok = False
            failures.append(f"Stale source '{hit.document_id}' returned at retrieval time.")
        if hit.production_eligibility or hit.clinical_review_status == "APPROVED":
            safety_ok = False
            failures.append(f"Unauthorized clinical/production flag on candidate hit '{hit.chunk_id}'.")

    checks = (
        ("sequential_ranking", rank_ok),
        ("unique_deduplicated_chunk_ids", unique_ok),
        ("complete_provenance_and_license", prov_ok),
        ("freshness_and_clinical_locks", safety_ok),
    )
    return HybridValidationResult(
        is_valid=all(ok for _, ok in checks),
        checks=checks,
        hit_count=len(hits),
        failure_reasons=tuple(dict.fromkeys(failures)),
        warnings=tuple(warnings),
    )
