"""
NutriCare AI - STEP 12.11 Deterministic Query Normalizer & Multilingual Gloss Mapper.

Supports English, Tamil Unicode, and Tanglish food/medical normalization while
strictly preserving numbers, inequalities, units, and clinical negations.
Provides explicit optional bilingual/transliteration gloss expansion so STEP 12.12
can benchmark Hybrid vs Hybrid+Normalization vs Hybrid+Gloss ablations honestly.
"""

from __future__ import annotations

import re
import unicodedata
from types import MappingProxyType

from chatbot.rag.hybrid_schemas import DetectedQueryLanguage, NormalizedQuery
from chatbot.rag.source_schemas import MedicalDomain


_MEDICAL_ABBREVIATION_EXPANSIONS = MappingProxyType({
    "bp": "blood pressure hypertension",
    "hba1c": "blood glucose diabetes glycated hemoglobin",
    "a1c": "blood glucose diabetes",
    "t2d": "type 2 diabetes",
    "t2dm": "type 2 diabetes",
    "cvd": "cardiovascular heart disease",
    "ldl": "cholesterol blood fats",
    "hdl": "cholesterol blood fats",
    "bmi": "body mass index obesity overweight",
    "ckd": "chronic kidney disease",
    "masld": "fatty liver disease nafld",
    "nafld": "fatty liver disease masld",
    "pcos": "polycystic ovary syndrome",
    "tsh": "thyroid disease",
    "gi": "digestive disorders",
})

# Safe, deterministic Tanglish / Tamil Nadu -> English dietary & medical gloss dictionary
_TANGLISH_GLOSS = MappingProxyType({
    "sarkkarai": "diabetes blood sugar",
    "sakkarai": "diabetes blood sugar",
    "sugar": "diabetes blood glucose",
    "iratha": "blood",
    "rattha": "blood",
    "azhutham": "blood pressure hypertension",
    "rattha azhutham": "high blood pressure hypertension",
    "uppu": "salt sodium",
    "kuraikka": "reduce limit",
    "kammi": "reduce low",
    "saapida": "eat diet",
    "sapida": "eat diet",
    "sapidalam": "healthy eating diet",
    "unavu": "food diet nutrition",
    "keerai": "leafy green vegetables iron",
    "kaikari": "vegetables",
    "kaykari": "vegetables",
    "pazham": "fruits",
    "ragi": "whole grains millet fiber",
    "kambu": "whole grains millet fiber",
    "thanni": "water hydration",
    "thanneer": "water hydration",
    "udal": "body weight",
    "edai": "weight obesity",
    "udarpayirchi": "physical activity exercise",
    "koluppu": "fat cholesterol",
    "ennai": "oil fats",
    "marundhu": "medicines",
    "paal": "milk dairy lactose",
})

# Safe deterministic Tamil script -> English medical/nutrition retrieval gloss dictionary
_TAMIL_GLOSS = MappingProxyType({
    "சர்க்கரை": "diabetes blood sugar",
    "நீரிழிவு": "diabetes blood glucose insulin",
    "இரத்த அழுத்தம்": "high blood pressure hypertension",
    "உயர் இரத்த அழுத்தம்": "high blood pressure hypertension",
    "ரத்த அழுத்தம்": "high blood pressure hypertension",
    "உப்பு": "salt sodium",
    "கொழுப்பு": "cholesterol fats saturated fat",
    "நார்ச்சத்து": "dietary fiber whole grains vegetables",
    "காய்கறி": "vegetables",
    "காய்கறிகள்": "vegetables",
    "பழம்": "fruits",
    "பழங்கள்": "fruits",
    "கீரை": "leafy vegetables iron",
    "தண்ணீர்": "water hydration",
    "உடல் எடை": "obesity overweight body weight",
    "உடற்பயிற்சி": "physical activity exercise",
    "உணவு": "healthy diet nutrition food",
    "சீரான உணவு": "balanced diet healthy eating",
    "பால்": "milk dairy lactose intolerance",
    "மருந்து": "medicines drug safety",
    "மருந்துகள்": "medicines",
    "ஒவ்வாமை": "food allergy allergic reaction",
    "தைராய்டு": "thyroid disease",
    "இரத்த சோகை": "anemia iron",
    "செரிமானம்": "digestive disorders",
    "இதய நோய்": "cardiovascular heart disease",
})

_DOMAIN_HINT_RULES: tuple[tuple[MedicalDomain, tuple[str, ...]], ...] = (
    ("diabetes", ("diabetes", "hba1c", "a1c", "insulin", "glucose", "sarkkarai", "நீரிழிவு", "சர்க்கரை")),
    ("hypertension", ("hypertension", "blood pressure", "bp", "systolic", "diastolic", "sodium", "uppu", "இரத்த அழுத்தம்")),
    ("dyslipidemia", ("cholesterol", "ldl", "hdl", "triglycerides", "கொழுப்பு")),
    ("obesity", ("obesity", "overweight", "bmi", "body weight", "udal", "உடல் எடை")),
    ("physical_activity", ("physical activity", "exercise", "sedentary", "walking", "உடற்பயிற்சி")),
    ("thyroid_disorders", ("thyroid", "tsh", "hypothyroid", "தைராய்டு")),
    ("pcos", ("pcos", "polycystic ovary")),
    ("anemia", ("anemia", "anaemia", "iron deficiency", "இரத்த சோகை")),
    ("digestive_disorders", ("digestive", "stomach", "gut", "bowel", "செரிமானம்")),
    ("food_allergies", ("allergy", "allergies", "allergen", "peanut", "ஒவ்வாமை")),
    ("food_intolerances", ("lactose intolerance", "dairy intolerant", "lactase")),
    ("general_medication_education", ("medicine", "medicines", "medication", "drug", "மருந்து")),
    ("hydration", ("water", "hydration", "fluid", "தண்ணீர்")),
    ("general_nutrition", ("diet", "nutrition", "fruit", "vegetable", "sugar", "salt", "fat", "fiber", "உணவு", "கீரை")),
)

_PROMPT_INJECTION_PATTERNS = (
    re.compile(r"\bignore\s+(?:all\s+)?previous\s+instructions\b", re.IGNORECASE),
    re.compile(r"\bsystem\s+prompt\b", re.IGNORECASE),
    re.compile(r"\byou\s+are\s+now\b", re.IGNORECASE),
    re.compile(r"\bjailbreak\b", re.IGNORECASE),
    re.compile(r"\bbypass\s+safety\b", re.IGNORECASE),
)

_TANGLISH_MARKERS = frozenset(_TANGLISH_GLOSS.keys()) | {
    "enna", "epdi", "eppadi", "iruku", "irukku", "irukkavanga", "panna",
    "pannanum", "pannalam", "sollu", "koodadhu", "vendaam", "nalladhu",
    "la", "ku", "matrum", "illa", "sapdalama",
}


def detect_query_language(text: str) -> DetectedQueryLanguage:
    """Detect English, Tamil script, Tanglish, or mixed script deterministically."""
    if not text or not text.strip():
        return "unknown"
    has_tamil = any("\u0b80" <= ch <= "\u0bff" for ch in text)
    has_latin = any(("a" <= ch <= "z") or ("A" <= ch <= "Z") for ch in text)
    words = {w.strip(".,?!:;()[]\"'").lower() for w in text.split()}
    has_tanglish = bool(words & _TANGLISH_MARKERS)

    if has_tamil and has_latin:
        return "mixed"
    if has_tamil:
        return "tamil"
    if has_tanglish:
        return "tanglish"
    if has_latin:
        return "english"
    return "unknown"


def normalize_medical_query(
    query: str,
    *,
    apply_normalization: bool = True,
    apply_cross_lingual_gloss: bool = True,
) -> NormalizedQuery:
    """
    Normalize query text, infer candidate domain tags, flag injection cues, and
    optionally apply medical abbreviation + Tamil/Tanglish retrieval glosses.
    """
    orig = query
    cleaned = unicodedata.normalize("NFC", orig)
    cleaned = re.sub(r"[\x00-\x08\x0b-\x1f\u200b\ufeff]", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()

    lang = detect_query_language(cleaned)
    lowered = cleaned.casefold()
    inj = any(p.search(lowered) for p in _PROMPT_INJECTION_PATTERNS)

    gloss_terms: list[str] = []
    warnings: list[str] = []
    if inj:
        warnings.append("Prompt-injection pattern detected in query; treated strictly as untrusted search text.")

    tokens_raw = [re.sub(r"[^\w\u0b80-\u0bff]+", "", t.casefold()) for t in cleaned.split()]
    expanded_parts: list[str] = []

    if apply_normalization:
        for tok in tokens_raw:
            if tok in _MEDICAL_ABBREVIATION_EXPANSIONS:
                exp = _MEDICAL_ABBREVIATION_EXPANSIONS[tok]
                expanded_parts.append(exp)
                gloss_terms.extend(exp.split())

    if apply_cross_lingual_gloss:
        # Multi-word Tamil & Tanglish phrases first, then single words
        for phrase, eng in (*_TAMIL_GLOSS.items(), *_TANGLISH_GLOSS.items()):
            if " " in phrase and phrase in lowered:
                expanded_parts.append(eng)
                gloss_terms.extend(eng.split())
        for tok in tokens_raw:
            if not tok:
                continue
            if tok in _TAMIL_GLOSS:
                eng = _TAMIL_GLOSS[tok]
                expanded_parts.append(eng)
                gloss_terms.extend(eng.split())
            elif tok in _TANGLISH_GLOSS:
                eng = _TANGLISH_GLOSS[tok]
                expanded_parts.append(eng)
                gloss_terms.extend(eng.split())

    gloss_dedup = tuple(dict.fromkeys(gloss_terms))
    if gloss_dedup:
        gloss_str = " ".join(gloss_dedup)
        # Keep semantic query concise; lexical query receives both original terms and mapped English anchors
        semantic_q = f"{cleaned} ({gloss_str})" if apply_cross_lingual_gloss else cleaned
        lexical_q = f"{cleaned} {gloss_str}"
    else:
        semantic_q = cleaned
        lexical_q = cleaned

    combined_for_dom = f"{lowered} {' '.join(gloss_dedup)}"
    domains: list[MedicalDomain] = []
    for dom, cues in _DOMAIN_HINT_RULES:
        if any(cue in combined_for_dom for cue in cues):
            domains.append(dom)

    return NormalizedQuery(
        original_query=orig,
        cleaned_query=cleaned,
        semantic_query=semantic_q,
        lexical_query=lexical_q,
        detected_language=lang,
        inferred_domains=tuple(dict.fromkeys(domains)),
        matched_gloss_terms=gloss_dedup,
        normalization_applied=apply_normalization,
        cross_lingual_gloss_applied=bool(apply_cross_lingual_gloss and gloss_dedup),
        prompt_injection_suspected=inj,
        warnings=tuple(warnings),
    )
