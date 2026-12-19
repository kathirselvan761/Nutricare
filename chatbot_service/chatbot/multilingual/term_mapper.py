"""
NutriCare AI - STEP 14 Clinical & Culinary Bilingual Term Preservation Mapper.
"""

from __future__ import annotations

import re
from types import MappingProxyType


_CLINICAL_GLOSSARY = MappingProxyType({
    "diabetes": ("நீரிழிவு நோய்", "Sarkkarai / Diabetes"),
    "hypertension": ("உயர் இரத்த அழுத்தம்", "Rattha azhutham / High BP"),
    "cholesterol": ("கொழுப்பு (Cholesterol)", "Koluppu / Cholesterol"),
    "anemia": ("இரத்த சோகை", "Blood iron low / Anemia"),
    "thyroid": ("தைராய்டு சுரப்பி", "Thyroid"),
    "fiber": ("நார்ச்சத்து", "Naarchathu / Fiber"),
    "sodium": ("உப்பு / சோடியம்", "Uppu / Sodium"),
    "water": ("தண்ணீர் / நீர்ச்சத்து", "Thanneer / Water"),
    "spinach_greens": ("கீரை வகைகள்", "Keerai varieties"),
    "finger_millet": ("கேழ்வரகு (ராகி)", "Ragi / Kelvaragu"),
    "pearl_millet": ("கம்பு", "Kambu"),
    "foxtail_millet": ("தினை", "Thinai"),
    "buttermilk": ("மோர்", "Mor / Buttermilk"),
})

_NUMERIC_UNIT_RE = re.compile(
    r"(?:<=|>=|<|>)?\s*\d+(?:\.\d+)?\s*(?:%|(?:g|mg|kg|cm|ml|l|kcal|mmhg|mg/dl|min|minutes|days)\b)",
    re.IGNORECASE,
)


def extract_preserved_measurements(text: str) -> tuple[str, ...]:
    """Extract numeric clinical measurements & units so multilingual formatting never alters them."""
    return tuple(dict.fromkeys(m.group(0).strip() for m in _NUMERIC_UNIT_RE.finditer(text)))


def map_multilingual_terms(concept_keys: list[str] | tuple[str, ...]) -> dict[str, dict[str, str]]:
    """Return bilingual EN/TA/Tanglish reference labels for verified educational concepts."""
    out: dict[str, dict[str, str]] = {}
    for key in concept_keys:
        if key in _CLINICAL_GLOSSARY:
            ta_val, tg_val = _CLINICAL_GLOSSARY[key]
            out[key] = {"english": key.replace("_", " "), "tamil": ta_val, "tanglish": tg_val}
    return out
