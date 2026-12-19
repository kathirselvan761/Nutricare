"""
NutriCare AI - STEP 12.13 Strict Citation Integrity Validator.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from chatbot.rag.rag_schemas import RagCitation


_CITATION_NUM_RE = re.compile(r"\[(\d+)\]")
_ABSTAIN_MARKERS = (
    "do not cover",
    "insufficient information",
    "not enough information",
    "cannot verify from the retrieved",
    "போதாது",
    "தகவல் இல்லை",
)


def validate_answer_citations(
    answer_text: str,
    citations: Sequence[RagCitation],
) -> tuple[bool, tuple[int, ...], tuple[str, ...]]:
    """
    Verify that every `[N]` reference in `answer_text` corresponds to a real provided
    citation index and that non-abstaining grounded answers include >=1 valid citation.
    """
    allowed = {c.citation_index for c in citations}
    raw_nums = [int(m.group(1)) for m in _CITATION_NUM_RE.finditer(answer_text)]
    unique_nums = tuple(dict.fromkeys(raw_nums))

    failures: list[str] = []
    invalid = [n for n in unique_nums if n not in allowed]
    if invalid:
        failures.append(f"Fabricated citation reference(s) detected: {invalid}")

    lowered = answer_text.casefold()
    is_abstaining = any(marker in lowered for marker in _ABSTAIN_MARKERS)
    if citations and not unique_nums and not is_abstaining:
        failures.append("Grounded RAG response omitted mandatory source citation tags [N].")

    return len(failures) == 0, unique_nums, tuple(failures)
