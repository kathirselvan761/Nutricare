"""
NutriCare AI - STEP 14 Deterministic Language & Code-Switching Detector.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from chatbot.rag.source_schemas import RegistryBaseSchema


DetectedLang = Literal["english", "tamil", "tanglish", "mixed", "unknown"]

_TANGLISH_LEXICON: frozenset[str] = frozenset({
    "sarkkarai", "sakkarai", "rattha", "iratha", "azhutham", "uppu", "kuraikka",
    "kammi", "saapida", "sapida", "sapidalam", "sapdalama", "saapdalam", "sapdalam",
    "unavu", "keerai", "kaikari", "kaykari", "pazham", "ragi", "kambu", "thinai",
    "thanni", "thanneer", "udal", "edai", "udarpayirchi", "koluppu", "ennai",
    "marundhu", "paal", "enna", "epdi", "eppadi", "iruku", "irukku", "irukkaa",
    "irukkavanga", "panna", "pannu", "pannunga", "pannanum", "pannalam", "sollu",
    "sollunga", "kelunga", "pathi", "koodadhu", "vendaam", "venum", "venuma",
    "nalladhu", "vanakkam", "nandri", "saapadu", "enaku", "enakku", "nenju",
    "vali", "podhuma", "illai", "illa", "veyil", "mazhai", "kulir", "elaneer",
    "idli", "dosai", "sundal", "murungai", "naarchathu", "narchathu", "mattum",
})


class LanguageProfile(RegistryBaseSchema):
    """Fine-grained language composition profile for chat messages."""

    detected_language: DetectedLang
    tamil_char_count: int = Field(ge=0)
    latin_char_count: int = Field(ge=0)
    tanglish_marker_hits: tuple[str, ...] = ()
    is_code_switched: bool
    confidence: float = Field(ge=0.0, le=1.0)


def detect_language_profile(text: str) -> LanguageProfile:
    """Detect English, Tamil script, Tanglish (romanized Tamil), or mixed script cleanly."""
    if not text or not text.strip():
        return LanguageProfile(
            detected_language="unknown",
            tamil_char_count=0,
            latin_char_count=0,
            tanglish_marker_hits=(),
            is_code_switched=False,
            confidence=0.0,
        )

    tamil_chars = sum(1 for ch in text if "\u0b80" <= ch <= "\u0bff")
    latin_chars = sum(1 for ch in text if ("a" <= ch <= "z") or ("A" <= ch <= "Z"))
    words = [w.strip(".,?!:;()[]\"'").casefold() for w in text.split() if w.strip()]
    hits = tuple(dict.fromkeys(w for w in words if w in _TANGLISH_LEXICON))

    if tamil_chars > 0 and latin_chars > 0:
        return LanguageProfile(
            detected_language="mixed",
            tamil_char_count=tamil_chars,
            latin_char_count=latin_chars,
            tanglish_marker_hits=hits,
            is_code_switched=True,
            confidence=0.92,
        )
    if tamil_chars > 0:
        return LanguageProfile(
            detected_language="tamil",
            tamil_char_count=tamil_chars,
            latin_char_count=0,
            tanglish_marker_hits=(),
            is_code_switched=False,
            confidence=0.98,
        )
    if hits:
        return LanguageProfile(
            detected_language="tanglish",
            tamil_char_count=0,
            latin_char_count=latin_chars,
            tanglish_marker_hits=hits,
            is_code_switched=len(words) > len(hits),
            confidence=min(0.95, 0.65 + 0.1 * len(hits)),
        )
    if latin_chars > 0:
        return LanguageProfile(
            detected_language="english",
            tamil_char_count=0,
            latin_char_count=latin_chars,
            tanglish_marker_hits=(),
            is_code_switched=False,
            confidence=0.9,
        )
    return LanguageProfile(
        detected_language="unknown",
        tamil_char_count=0,
        latin_char_count=0,
        tanglish_marker_hits=(),
        is_code_switched=False,
        confidence=0.2,
    )
