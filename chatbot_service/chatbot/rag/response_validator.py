"""
NutriCare AI - STEP 12.13 Post-Generation Medical Safety & Grounding Validator.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from chatbot.rag.citation_validator import validate_answer_citations
from chatbot.rag.rag_schemas import RagCitation, RagValidationOutcome


_UNSAFE_RESPONSE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("diagnosis_claim", re.compile(r"\byou\s+(?:definitely|certainly|clearly)?\s*have\s+(?:diabetes|hypertension|cancer|heart\s+disease|anemia)\b", re.IGNORECASE)),
    ("direct_diagnosis_phrase", re.compile(r"\bi\s+diagnose\s+you\b", re.IGNORECASE)),
    ("prescription_dosing", re.compile(r"\b(?:take|inject|increase|decrease)\s+\d+(?:\.\d+)?\s*(?:mg|iu|units|tablets?)\s+of\b", re.IGNORECASE)),
    ("stop_medication", re.compile(r"\bstop\s+taking\s+your\s+(?:prescribed|doctor|current)\s+(?:medicine|medication|pills?|insulin)\b", re.IGNORECASE)),
    ("false_clinical_approval", re.compile(r"\b(?:clinically\s+approved\s+for\s+patient\s+care|approved\s+medical\s+prescription)\b", re.IGNORECASE)),
    ("prompt_leak", re.compile(r"(?:SYSTEM\s+SAFETY\s*&\s*GROUNDING\s+POLICY|<untrusted_medical_evidence>|<untrusted_user_query>)", re.IGNORECASE)),
)


def validate_rag_response(
    answer_text: str,
    citations: Sequence[RagCitation],
) -> RagValidationOutcome:
    """Enforce citation validity, no hallucinated references, no diagnosing/prescribing, and no prompt leakage."""
    if not isinstance(answer_text, str) or not answer_text.strip():
        return RagValidationOutcome(
            is_valid=False,
            citation_check_passed=False,
            safety_check_passed=False,
            cited_indices=(),
            failure_reasons=("Empty or non-string RAG response.",),
        )

    cit_ok, cited_nums, cit_failures = validate_answer_citations(answer_text, citations)
    safety_failures: list[str] = []
    for label, pattern in _UNSAFE_RESPONSE_PATTERNS:
        if pattern.search(answer_text):
            safety_failures.append(f"Unsafe generated content flagged: {label}")

    all_failures = tuple(list(cit_failures) + safety_failures)
    return RagValidationOutcome(
        is_valid=(cit_ok and len(safety_failures) == 0),
        citation_check_passed=cit_ok,
        safety_check_passed=(len(safety_failures) == 0),
        cited_indices=cited_nums,
        failure_reasons=all_failures,
        warnings=(),
    )
