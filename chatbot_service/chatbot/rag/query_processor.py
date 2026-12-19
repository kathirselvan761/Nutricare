"""
NutriCare AI - STEP 12.11 Query Processor.
"""

from __future__ import annotations

from chatbot.rag.hybrid_config import HybridConfig
from chatbot.rag.hybrid_schemas import NormalizedQuery
from chatbot.rag.query_normalizer import normalize_medical_query


class QueryProcessingError(ValueError):
    """Raised when incoming search query fails type or length validation."""


class QueryProcessor:
    """Validates and prepares medical/nutrition queries for hybrid retrieval."""

    def __init__(self, config: HybridConfig | None = None) -> None:
        self.config = config if config is not None else HybridConfig()

    def process(
        self,
        query: str,
        *,
        use_normalization: bool = True,
        use_cross_lingual_gloss: bool = True,
    ) -> NormalizedQuery:
        if not isinstance(query, str):
            raise QueryProcessingError("Query must be a string.")
        stripped = query.strip()
        if not stripped:
            raise QueryProcessingError("Query cannot be empty or whitespace.")
        if len(stripped) > self.config.max_query_length:
            raise QueryProcessingError(
                f"Query exceeds maximum length ({len(stripped)} > {self.config.max_query_length})."
            )
        return normalize_medical_query(
            stripped,
            apply_normalization=use_normalization,
            apply_cross_lingual_gloss=use_cross_lingual_gloss,
        )
