"""
NutriCare AI - STEP 12.11 Hybrid Medical Retrieval Configuration.
"""

from __future__ import annotations

from dataclasses import dataclass

from chatbot.rag.chunking_config import DEFAULT_NHS_REFRESH_DAYS, HARD_MAX_REFRESH_DAYS
from chatbot.rag.source_config import (
    CLINICAL_USE_ALLOWED,
    DEFAULT_FAIL_CLOSED,
    DEFAULT_INGESTION_ALLOWED,
    DEFAULT_PATIENT_FACING_ALLOWED,
)


HYBRID_SCHEMA_VERSION = "1.0.0"
HYBRID_RETRIEVER_VERSION = "nutricare-hybrid-rrf/1.0.0"

DEFAULT_RRF_K = 60
DEFAULT_SEMANTIC_WEIGHT = 1.0
DEFAULT_LEXICAL_WEIGHT = 1.0
DEFAULT_TOP_K = 5
MAX_TOP_K = 25
DEFAULT_CANDIDATE_POOL_K = 30
MAX_QUERY_LENGTH = 2000


class HybridConfigError(ValueError):
    """Raised when hybrid retrieval configuration violates safety bounds."""


@dataclass(frozen=True, slots=True)
class HybridConfig:
    """Immutable fail-closed configuration for hybrid FAISS + BM25 retrieval."""

    schema_version: str = HYBRID_SCHEMA_VERSION
    retriever_version: str = HYBRID_RETRIEVER_VERSION
    rrf_k: int = DEFAULT_RRF_K
    semantic_weight: float = DEFAULT_SEMANTIC_WEIGHT
    lexical_weight: float = DEFAULT_LEXICAL_WEIGHT
    default_top_k: int = DEFAULT_TOP_K
    max_top_k: int = MAX_TOP_K
    candidate_pool_k: int = DEFAULT_CANDIDATE_POOL_K
    max_query_length: int = MAX_QUERY_LENGTH
    min_fusion_score: float = 0.0
    nhs_refresh_max_age_days: int = DEFAULT_NHS_REFRESH_DAYS
    fail_closed: bool = DEFAULT_FAIL_CLOSED
    require_freshness_enforcement: bool = True
    require_eligibility_enforcement: bool = True
    require_license_preservation: bool = True
    allow_production_retrieval: bool = DEFAULT_INGESTION_ALLOWED
    patient_facing_allowed: bool = DEFAULT_PATIENT_FACING_ALLOWED
    clinical_use_allowed: bool = CLINICAL_USE_ALLOWED

    def __post_init__(self) -> None:
        if self.schema_version != "1.0.0":
            raise HybridConfigError(f"Unsupported hybrid schema version: {self.schema_version!r}")
        if isinstance(self.rrf_k, bool) or not isinstance(self.rrf_k, int) or not 1 <= self.rrf_k <= 200:
            raise HybridConfigError(f"Invalid rrf_k: {self.rrf_k!r}")
        for name, w in (("semantic_weight", self.semantic_weight), ("lexical_weight", self.lexical_weight)):
            if isinstance(w, bool) or not isinstance(w, (int, float)) or not 0.0 <= float(w) <= 5.0:
                raise HybridConfigError(f"Invalid {name}: {w!r}")
        if float(self.semantic_weight) + float(self.lexical_weight) <= 0.0:
            raise HybridConfigError("At least one retrieval modality weight must be > 0.")
        for name, val, lo, hi in (
            ("default_top_k", self.default_top_k, 1, MAX_TOP_K),
            ("max_top_k", self.max_top_k, 1, MAX_TOP_K),
            ("candidate_pool_k", self.candidate_pool_k, 1, 50),
            ("max_query_length", self.max_query_length, 32, 10_000),
            ("nhs_refresh_max_age_days", self.nhs_refresh_max_age_days, 1, HARD_MAX_REFRESH_DAYS),
        ):
            if isinstance(val, bool) or not isinstance(val, int) or not lo <= val <= hi:
                raise HybridConfigError(f"Invalid {name}: {val!r}")
        if self.default_top_k > self.max_top_k:
            raise HybridConfigError("default_top_k cannot exceed max_top_k.")

        for name, val in (
            ("fail_closed", self.fail_closed),
            ("require_freshness_enforcement", self.require_freshness_enforcement),
            ("require_eligibility_enforcement", self.require_eligibility_enforcement),
            ("require_license_preservation", self.require_license_preservation),
        ):
            if val is not True:
                raise HybridConfigError(f"Mandatory hybrid safety setting '{name}' must remain True.")

        for name, val in (
            ("allow_production_retrieval", self.allow_production_retrieval),
            ("patient_facing_allowed", self.patient_facing_allowed),
            ("clinical_use_allowed", self.clinical_use_allowed),
        ):
            if val is not False:
                raise HybridConfigError(f"Mandatory hybrid restriction '{name}' must remain False.")
