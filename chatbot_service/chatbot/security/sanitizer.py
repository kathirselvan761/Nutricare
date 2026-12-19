"""
NutriCare AI - STEP 22 Log & Error Secret/PII Redaction Helpers.
"""

from __future__ import annotations

import re


_BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]{8,}", re.IGNORECASE)
_GOOGLE_KEY_RE = re.compile(r"AIza[0-9A-Za-z\-_]{20,}")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")


def mask_secret(value: str | None) -> str:
    if not value:
        return "<empty>"
    if len(value) <= 8:
        return "****"
    return f"{value[:3]}***{value[-3:]}"


def sanitize_log_text(text: str) -> str:
    """Scrub API keys, Bearer tokens, and email addresses from logs cleanly."""
    scrubbed = _BEARER_RE.sub(r"\1[REDACTED_TOKEN]", text)
    scrubbed = _GOOGLE_KEY_RE.sub("[REDACTED_API_KEY]", scrubbed)
    scrubbed = _EMAIL_RE.sub("[REDACTED_EMAIL]", scrubbed)
    return scrubbed
