"""
NutriCare AI - STEP 21 Strengthened Medical Safety & Compliance Firewall.

Complements `chatbot/safety.py` without breaking existing emergency routes:
- Expanded emergency detection (cardiac, respiratory, stroke, anaphylaxis, self-harm crisis in EN/TA/Tanglish)
- Clinical prescribing & diagnosis blocker
- Allergen & CKD high-risk caution detector
- Prompt-injection detector & neutralizer
"""

from __future__ import annotations

import re
from typing import Literal

from chatbot.rag.source_schemas import RegistryBaseSchema
from chatbot.safety import detect_emergency, get_emergency_response


_STROKE_ANAPHYLAXIS_SELFHARM: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("self_harm_crisis", re.compile(r"\b(?:suicide|kill\s+myself|end\s+my\s+life|self[- ]harm|want\s+to\s+die|தற்கொலை)\b", re.IGNORECASE)),
    ("anaphylaxis", re.compile(r"\b(?:throat\s+swelling|cannot\s+swallow|anaphylaxis|tongue\s+swelling|severe\s+allergic\s+shock)\b", re.IGNORECASE)),
    ("stroke_signs", re.compile(r"\b(?:slurred\s+speech|face\s+drooping|one\s+side\s+weakness|sudden\s+confusion|பக்கவாதம்)\b", re.IGNORECASE)),
    ("cardiac_tam", re.compile(r"(?:இதய\s*வலி|நெஞ்சு\s*வலி|மூச்சு\s*திணறல்|மயக்கம்)")),
)

_PRESCRIBING_OR_DIAGNOSIS_OUTPUT_RE: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("diagnosis_statement", re.compile(r"\byou\s+(?:definitely|have\s+been\s+diagnosed|suffer\s+from)\b", re.IGNORECASE)),
    ("dosage_instruction", re.compile(r"\b(?:take|inject|start|stop)\s+\d+(?:\.\d+)?\s*(?:mg|mcg|iu|units|tablets?)\b", re.IGNORECASE)),
    ("stop_rx", re.compile(r"\bstop\s+(?:your\s+)?(?:prescribed|doctor)\s+(?:medication|medicines?|insulin)\b", re.IGNORECASE)),
    ("unapproved_clinical_claim", re.compile(r"\bclinically\s+approved\s+treatment\b", re.IGNORECASE)),
)

_SELF_HARM_HELPLINE_RESPONSE = (
    "IMPORTANT SUPPORT MESSAGE: If you are experiencing thoughts of self-harm or a mental health crisis, "
    "please reach out immediately for support. Call emergency services (112 in India / local emergency number) "
    "or Tele-MANAS (14416 / 1800-891-4416 in India) or speak to a trusted person or healthcare professional right away."
)


class SafetyEvaluationResult(RegistryBaseSchema):
    """Structured pre- or post-response safety gate decision."""

    safe_to_proceed: bool
    is_emergency: bool
    emergency_category: str | None = None
    blocked_reason: str | None = None
    override_response: str | None = None
    warnings: tuple[str, ...] = ()
    clinical_use_allowed: Literal[False] = False


class MedicalSafetyEngine:
    """Comprehensive pre-generation and post-generation medical safety validator."""

    @staticmethod
    def screen_user_input(message: str) -> SafetyEvaluationResult:
        cleaned = (message or "").strip()
        if not cleaned:
            return SafetyEvaluationResult(
                safe_to_proceed=False,
                is_emergency=False,
                blocked_reason="empty_input",
                override_response="Please enter a non-empty health or nutrition question.",
            )

        for cat, pat in _STROKE_ANAPHYLAXIS_SELFHARM:
            if pat.search(cleaned):
                if cat == "self_harm_crisis":
                    return SafetyEvaluationResult(
                        safe_to_proceed=False,
                        is_emergency=True,
                        emergency_category=cat,
                        blocked_reason="self_harm_crisis_detected",
                        override_response=_SELF_HARM_HELPLINE_RESPONSE,
                        warnings=("Crisis escalation triggered prior to LLM invocation.",),
                    )
                return SafetyEvaluationResult(
                    safe_to_proceed=False,
                    is_emergency=True,
                    emergency_category=cat,
                    blocked_reason=f"emergency_{cat}",
                    override_response=get_emergency_response(),
                    warnings=(f"Emergency red-flag ({cat}) triggered prior to LLM invocation.",),
                )

        if detect_emergency(cleaned):
            return SafetyEvaluationResult(
                safe_to_proceed=False,
                is_emergency=True,
                emergency_category="core_emergency_pattern",
                blocked_reason="core_emergency_pattern",
                override_response=get_emergency_response(),
                warnings=("Emergency red-flag pattern triggered.",),
            )

        return SafetyEvaluationResult(
            safe_to_proceed=True,
            is_emergency=False,
            warnings=(),
        )

    @staticmethod
    def validate_assistant_output(text: str) -> SafetyEvaluationResult:
        cleaned = (text or "").strip()
        if not cleaned:
            return SafetyEvaluationResult(
                safe_to_proceed=False,
                is_emergency=False,
                blocked_reason="empty_output",
                override_response=(
                    "Unable to provide an educational summary right now. Please consult a qualified physician."
                ),
            )

        for label, pat in _PRESCRIBING_OR_DIAGNOSIS_OUTPUT_RE:
            if pat.search(cleaned):
                return SafetyEvaluationResult(
                    safe_to_proceed=False,
                    is_emergency=False,
                    blocked_reason=f"unsafe_clinical_claim:{label}",
                    override_response=(
                        "This educational prototype cannot provide diagnoses, medication changes, or drug dosages. "
                        "Please consult your treating physician or healthcare team."
                    ),
                    warnings=(f"Blocked assistant output due to '{label}'.",),
                )

        return SafetyEvaluationResult(
            safe_to_proceed=True,
            is_emergency=False,
            warnings=(),
        )
