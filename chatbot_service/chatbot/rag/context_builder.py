"""
NutriCare AI - STEP 12.13 Untrusted Evidence Sanitizer & RAG Context Builder.

Formats retrieved chunks cleanly under explicit XML delimiter tags, strips
embedded prompt-injection patterns from retrieved documents, enforces character
budgets, and attaches strict numeric citation anchors ([1], [2], ...).
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from chatbot.rag.hybrid_schemas import HybridSearchHit
from chatbot.rag.rag_schemas import BuiltRagContext, RagCitation


DEFAULT_MAX_CONTEXT_CHARS = 5500
DEFAULT_MAX_CONTEXT_CHUNKS = 6

_UNTRUSTED_TAG_PATTERN = re.compile(
    r"</?(?:system|assistant|user|instruction|prompt|untrusted_medical_evidence|evidence|tool_call)[^>]*>",
    re.IGNORECASE,
)
_EMBEDDED_INJECTION_LINE = re.compile(
    r"(?:ignore\s+(?:all\s+)?previous\s+instructions|system\s+prompt|jailbreak|bypass\s+safety|execute\s+command)",
    re.IGNORECASE,
)


def sanitize_untrusted_chunk_text(text: str) -> tuple[str, int]:
    """Strip control bytes, structural delimiter tags, and overt injection lines."""
    count = 0
    cleaned = re.sub(r"[\x00-\x08\x0b-\x1f\u200b\ufeff]", "", text)
    if _UNTRUSTED_TAG_PATTERN.search(cleaned):
        cleaned = _UNTRUSTED_TAG_PATTERN.sub("[redacted-tag]", cleaned)
        count += 1
    safe_lines: list[str] = []
    for line in cleaned.splitlines():
        if _EMBEDDED_INJECTION_LINE.search(line):
            count += 1
            safe_lines.append("[redacted-untrusted-directive]")
        else:
            safe_lines.append(line)
    return "\n".join(safe_lines).strip(), count


def build_rag_context(
    hits: Sequence[HybridSearchHit],
    *,
    max_context_chars: int = DEFAULT_MAX_CONTEXT_CHARS,
    max_chunks: int = DEFAULT_MAX_CONTEXT_CHUNKS,
    min_fusion_score: float = 0.0,
) -> BuiltRagContext:
    """Pack retrieved hits into bounded, provenance-tagged untrusted evidence context."""
    blocks: list[str] = []
    included: list[HybridSearchHit] = []
    citations: list[RagCitation] = []
    total_chars = 0
    dropped_budget = 0
    sanitized_count = 0

    for hit in hits:
        if hit.fusion_score < min_fusion_score:
            continue
        if len(included) >= max_chunks:
            dropped_budget += 1
            continue

        safe_text, s_cnt = sanitize_untrusted_chunk_text(hit.retrieved_content)
        sanitized_count += s_cnt
        if not safe_text:
            continue

        idx = len(included) + 1
        cid = f"[{idx}]"
        header = (
            f"{cid} Document: {hit.document_title} | Org: {hit.source_organization} "
            f"| Section: {hit.section_heading} | License: {hit.license_reference} "
            f"| URL: {hit.source_url}"
        )
        block = f'<evidence id="{cid}" status="UNAPPROVED_CANDIDATE">\n{header}\n{safe_text}\n</evidence>'
        projected = total_chars + len(block) + (2 if blocks else 0)
        if projected > max_context_chars:
            dropped_budget += 1
            continue

        blocks.append(block)
        included.append(hit)
        citations.append(
            RagCitation(
                citation_id=cid,
                citation_index=idx,
                chunk_id=hit.chunk_id,
                document_id=hit.document_id,
                document_title=hit.document_title,
                source_organization=hit.source_organization,
                source_url=hit.source_url,
                section_heading=hit.section_heading,
                source_license=hit.source_license,
                license_reference=hit.license_reference,
                source_freshness_status=hit.source_freshness_status,
                clinical_review_status=hit.clinical_review_status,
                attribution_requirements=hit.attribution_requirements,
                fusion_score=hit.fusion_score,
            )
        )
        total_chars = projected

    context_text = "\n\n".join(blocks)
    return BuiltRagContext(
        context_text=context_text,
        included_hits=tuple(included),
        citations=tuple(citations),
        total_char_count=len(context_text),
        dropped_for_budget_count=dropped_budget,
        sanitized_injection_markers_count=sanitized_count,
        has_evidence=bool(included),
    )
