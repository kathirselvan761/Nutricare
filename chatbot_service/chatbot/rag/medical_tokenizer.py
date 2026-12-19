"""
NutriCare AI - STEP 12.10 Unicode-Aware Medical, Multilingual & Numeric Tokenizer.

Preserves:
- English medical terminology & abbreviations (`hba1c`, `bp`, `ldl`, `hdl`, `masld`, `nafld`, `ckd`, `pcos`, `tsh`, `bmi`).
- Tamil Unicode words without corrupting vowel signs or virama ligatures (`[\u0b80-\u0bff]+`).
- Tanglish and Indian dietary vocabulary (`ragi`, `keerai`, `sambar`, `idli`, `dosai`, `kambu`).
- Numerical expressions, decimals, ranges, inequality operators (`<=7.0%`, `<120`, `5g`, `130-139`), and compound units (`mg/dl`, `mmhg`, `g/day`, `mmol/l`).
- Critical clinical negations and bigram cues (`no`, `not`, `never`, `avoid`, `without`, `contraindicated`, `do_not`).
"""

from __future__ import annotations

import re
import unicodedata


_NEUTRAL_STOPWORDS = frozenset({
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
    "of", "to", "in", "on", "for", "at", "by", "from", "as", "it", "its",
    "this", "that", "these", "those", "their", "them", "they", "you", "your",
    "we", "our", "and", "or", "which", "who", "whom", "what", "also", "such",
})

_NEGATION_WORDS = frozenset({
    "no", "not", "nor", "never", "avoid", "without", "except", "unless",
    "contraindicated", "don't", "dont", "cannot", "can't", "cant",
    "இல்லை", "வேண்டாம்", "தவிர்க்கவும்", "koodadhu", "vendaam", "illa",
})

_UNIT_COMPOUNDS_RE = re.compile(
    r"(?:mg/dl|mmol/l|meq/l|mg/day|g/day|mcg|mm\s*hg|mmhg|kcal|kg/m2|kg/m²)",
    re.IGNORECASE,
)

# Token unit pattern matching:
# - inequality + number (+ optional %): <=7.0%, >=180, <120, ≤10%
# - numeric ranges: 120-129, 20-30%, 5.5-6.4
# - numbers + % or numbers + unit-letter suffix: 400g, 5g, 7.0%, 10%
# - compound medical ratios/slashes like mg/dl, mm/hg, type-2, t2dm
# - hyphenated alphanum or words: type-2, non-alcoholic, pre-eclampsia
# - Tamil Unicode sequences
_TOKEN_RE = re.compile(
    r"(?:<=|>=|<|>|≤|≥)\s*\d+(?:[.,]\d+)?%?"
    r"|\d+(?:[.,]\d+)?(?:\s*[-–/]\s*\d+(?:[.,]\d+)?)%?"
    r"|[A-Za-z0-9]+(?:[-/][A-Za-z0-9]+)+%?"
    r"|[A-Za-z0-9]+%?"
    r"|[\u0b80-\u0bff]+",
    re.UNICODE,
)

_INEQ_SYMBOL_WORDS = {
    "<=": "le",
    ">=": "ge",
    "≤": "le",
    "≥": "ge",
    "<": "lt",
    ">": "gt",
}


def tokenize_medical_text(text: str) -> list[str]:
    """
    Deterministically tokenize multilingual medical/nutritional text cleanly
    while keeping numbers, units, inequalities, negations, Tamil, and Tanglish intact.
    """
    if not isinstance(text, str):
        raise ValueError("Input text must be a string for medical tokenization.")

    normalized = unicodedata.normalize("NFC", text).strip()
    if not normalized:
        return []

    # Normalize Unicode dashes and inequalities lightly inside a local copy
    prepped = (
        normalized.replace("–", "-")
        .replace("—", "-")
        .replace("−", "-")
        .replace("\xa0", " ")
        .replace("²", "2")
        .casefold()
    )

    tokens: list[str] = []

    # Preserve multi-word unit phrases explicitly (e.g. "mm hg" -> "mmhg")
    for um in _UNIT_COMPOUNDS_RE.finditer(prepped):
        canon_u = re.sub(r"\s+", "", um.group(0)).lower()
        tokens.append(canon_u)

    raw_matches = _TOKEN_RE.findall(prepped)
    prev_tok: str | None = None

    for raw in raw_matches:
        tok = re.sub(r"\s+", "", raw)
        if not tok:
            continue

        # Handle inequality prefixed values like <=7.0% -> keep <=7.0%, le_7.0, 7.0, 7.0%
        ineq_prefix = ""
        for sym in ("<=", ">=", "≤", "≥", "<", ">"):
            if tok.startswith(sym):
                ineq_prefix = sym
                break

        if ineq_prefix:
            rest = tok[len(ineq_prefix) :]
            ascii_sym = {"≤": "<=", "≥": ">="}.get(ineq_prefix, ineq_prefix)
            tokens.append(f"{ascii_sym}{rest}")
            word_op = _INEQ_SYMBOL_WORDS[ineq_prefix]
            if rest:
                tokens.append(f"{word_op}_{rest.rstrip('%')}")
                tokens.append(rest)
                if rest.endswith("%") and len(rest) > 1:
                    tokens.append(rest[:-1])
            prev_tok = tokens[-1]
            continue

        if tok in _NEUTRAL_STOPWORDS:
            prev_tok = tok
            continue

        tokens.append(tok)

        # Preserve attached number/unit forms e.g. 400g -> also 400, g; type-2 -> also type, 2; mg/dl -> also mg, dl
        if tok.endswith("%") and len(tok) > 1:
            tokens.append(tok[:-1])
        m_num_unit = re.fullmatch(r"(\d+(?:\.\d+)?)([a-z]+)", tok)
        if m_num_unit:
            tokens.append(m_num_unit.group(1))
            if len(m_num_unit.group(2)) >= 1:
                tokens.append(m_num_unit.group(2))

        if "-" in tok or "/" in tok:
            for part in re.split(r"[-/]", tok):
                part_clean = part.rstrip("%")
                if part_clean and part_clean not in _NEUTRAL_STOPWORDS and part_clean != tok:
                    tokens.append(part_clean)

        # Emit safe negation bigrams (e.g. do_not, avoid_salt, no_added)
        if prev_tok in _NEGATION_WORDS or tok in _NEGATION_WORDS:
            if prev_tok:
                tokens.append(f"{prev_tok}_{tok}")

        prev_tok = tok

    return tokens
