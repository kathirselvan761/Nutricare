"""
NutriCare AI - STEP 12.13 Research-Restricted Gemini RAG Orchestration Service.

Pipeline:
1. Emergency red-flag screening BEFORE retrieval or Gemini calls.
2. Query language / intent analysis (EN / Tamil / Tanglish).
3. Fail-closed production gate (blocks patient-facing RAG until clinical_review approves sources).
4. Hybrid FAISS + BM25 RRF retrieval (mode="candidate_research") with freshness gating.
5. Injection-sanitized context builder & delimited grounded prompt.
6. Injectable GeminiService generation call (offline testable with mocks).
7. Citation integrity + medical safety response validation, with safe fail-closed fallbacks.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

from chatbot.config import GEMINI_MODEL
from chatbot.gemini_service import GeminiService
from chatbot.rag.context_builder import DEFAULT_MAX_CONTEXT_CHARS, DEFAULT_MAX_CONTEXT_CHUNKS, build_rag_context
from chatbot.rag.hybrid_retriever import HybridRetriever
from chatbot.rag.hybrid_schemas import HybridMetadataFilter
from chatbot.rag.query_normalizer import detect_query_language
from chatbot.rag.rag_fallback import (
    RESEARCH_RAG_DISCLAIMER,
    get_generation_fallback,
    get_no_evidence_fallback,
    get_production_locked_fallback,
)
from chatbot.rag.rag_prompt_builder import build_rag_prompt, resolve_target_response_language
from chatbot.rag.rag_schemas import RagChatRequest, RagChatResponse
from chatbot.rag.response_validator import validate_rag_response
from chatbot.rag.source_config import SourceRegistryConfig
from chatbot.rag.source_registry import MedicalSourceRegistry
from chatbot.safety import detect_emergency, get_emergency_response


DEFAULT_MIN_EVIDENCE_FUSION_SCORE = 0.005


class RagServiceError(RuntimeError):
    """Raised when RAG service dependencies fail unrecoverably."""


class ResearchRagService:
    """Fail-closed, research-only RAG chatbot service integrating HybridRetriever & GeminiService."""

    def __init__(
        self,
        *,
        retriever: HybridRetriever | None = None,
        gemini_service: Any | None = None,
        registry: MedicalSourceRegistry | None = None,
        max_context_chars: int = DEFAULT_MAX_CONTEXT_CHARS,
        max_context_chunks: int = DEFAULT_MAX_CONTEXT_CHUNKS,
        min_evidence_fusion_score: float = DEFAULT_MIN_EVIDENCE_FUSION_SCORE,
    ) -> None:
        self._retriever = retriever
        self._gemini_service = gemini_service
        self._registry = registry
        self.max_context_chars = max_context_chars
        self.max_context_chunks = max_context_chunks
        self.min_evidence_fusion_score = min_evidence_fusion_score

    def _get_registry(self) -> MedicalSourceRegistry:
        if self._registry is None:
            if self._retriever is not None:
                self._registry = self._retriever._registry
            else:
                self._registry = MedicalSourceRegistry.load(SourceRegistryConfig())
        return self._registry

    def _get_retriever(self) -> HybridRetriever:
        if self._retriever is None:
            self._retriever = HybridRetriever.from_disk()
        return self._retriever

    def _get_gemini(self) -> Any:
        if self._gemini_service is None:
            self._gemini_service = GeminiService()
        return self._gemini_service

    def get_governance_status(self, *, reference_utc: datetime | None = None) -> dict[str, Any]:
        """Return safe non-secret RAG governance status."""
        ref_dt = reference_utc if reference_utc is not None else datetime.now(timezone.utc)
        reg = self._get_registry()
        eligible = reg.list_eligible_documents(reference_date=ref_dt.date())
        return {
            "rag_mode": "RESEARCH_ONLY_CANDIDATE",
            "production_rag_enabled": False,
            "clinical_use_allowed": False,
            "patient_facing_allowed": False,
            "eligible_documents_count": len(eligible),
            "total_registered_documents": len(reg.list_documents()),
            "retriever_loaded": self._retriever is not None,
        }

    def answer_query(
        self,
        request: RagChatRequest,
        *,
        reference_utc: datetime | None = None,
    ) -> RagChatResponse:
        t0 = time.perf_counter()
        detected_lang = detect_query_language(request.query)
        resp_lang = resolve_target_response_language(detected_lang, request.language_preference)

        # Step 1: Mandatory emergency red-flag check BEFORE retrieval or Gemini
        if detect_emergency(request.query):
            return RagChatResponse(
                success=True,
                mode=request.mode,
                detected_language=detected_lang,
                response_language=resp_lang,
                emergency=True,
                response_type="emergency",
                answer=get_emergency_response(),
                citations=(),
                warnings=("Emergency red-flag symptoms detected; retrieval and LLM bypassed.",),
                validation_passed=True,
                fallback_reason="emergency_safety_bypass",
                model="rule-based-safety",
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
                clinical_use_allowed=False,
                patient_facing_allowed=False,
                disclaimer=RESEARCH_RAG_DISCLAIMER,
            )

        ref_dt = reference_utc if reference_utc is not None else datetime.now(timezone.utc)

        # Step 2: Strict fail-closed production lock when 0 clinically approved documents exist
        if request.mode == "production":
            reg = self._get_registry()
            eligible = reg.list_eligible_documents(reference_date=ref_dt.date())
            if not eligible:
                return RagChatResponse(
                    success=True,
                    mode="production",
                    detected_language=detected_lang,
                    response_language=resp_lang,
                    emergency=False,
                    response_type="production_locked",
                    answer=get_production_locked_fallback(resp_lang),
                    citations=(),
                    warnings=(
                        "Production RAG blocked: zero clinically approved medical sources (clinical_use_allowed=False).",
                    ),
                    validation_passed=True,
                    fallback_reason="zero_clinically_approved_documents",
                    model="fail-closed-governance-gate",
                    latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
                    clinical_use_allowed=False,
                    patient_facing_allowed=False,
                    disclaimer=RESEARCH_RAG_DISCLAIMER,
                )
            # Even if somehow eligible docs existed later, enforce no unreviewed patient release here:
            return RagChatResponse(
                success=True,
                mode="production",
                detected_language=detected_lang,
                response_language=resp_lang,
                emergency=False,
                response_type="production_locked",
                answer=get_production_locked_fallback(resp_lang),
                citations=(),
                warnings=("Production patient-facing RAG remains locked in prototype configuration.",),
                validation_passed=True,
                fallback_reason="patient_facing_disabled_in_prototype",
                model="fail-closed-governance-gate",
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
                clinical_use_allowed=False,
                patient_facing_allowed=False,
                disclaimer=RESEARCH_RAG_DISCLAIMER,
            )

        # Step 3: Hybrid retrieval in candidate_research mode
        retriever = self._get_retriever()
        meta_filter = (
            HybridMetadataFilter(medical_domains=request.medical_domains)
            if request.medical_domains
            else None
        )
        search_res = retriever.retrieve(
            request.query,
            top_k=request.top_k,
            mode="candidate_research",
            metadata_filter=meta_filter,
            reference_utc=ref_dt,
            use_query_normalization=True,
            use_cross_lingual_gloss=True,
        )

        # Step 4: Build sanitized evidence context and check sufficiency
        built = build_rag_context(
            search_res.hits,
            max_context_chars=self.max_context_chars,
            max_chunks=min(request.top_k, self.max_context_chunks),
            min_fusion_score=self.min_evidence_fusion_score,
        )
        warnings: list[str] = list(search_res.warnings)
        if built.sanitized_injection_markers_count > 0:
            warnings.append("Prompt-injection markers detected in retrieved text were neutralized.")

        if not built.has_evidence:
            return RagChatResponse(
                success=True,
                mode=request.mode,
                detected_language=detected_lang,
                response_language=resp_lang,
                emergency=False,
                response_type="rag_fallback_no_evidence",
                answer=get_no_evidence_fallback(resp_lang),
                citations=(),
                warnings=tuple(dict.fromkeys(warnings)),
                validation_passed=True,
                fallback_reason="insufficient_fresh_candidate_evidence",
                model="rag-fallback-gate",
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
                clinical_use_allowed=False,
                patient_facing_allowed=False,
                disclaimer=RESEARCH_RAG_DISCLAIMER,
            )

        # Step 5: Delimited prompt + Gemini generation
        prompt = build_rag_prompt(
            user_query=request.query,
            built_context=built,
            response_language=resp_lang,
        )
        try:
            raw_answer = self._get_gemini().generate_response(prompt)
        except Exception:
            warnings.append("Gemini generation unavailable; safe fail-closed fallback returned.")
            return RagChatResponse(
                success=True,
                mode=request.mode,
                detected_language=detected_lang,
                response_language=resp_lang,
                emergency=False,
                response_type="rag_fallback_llm_unavailable",
                answer=get_generation_fallback(resp_lang),
                citations=built.citations,
                warnings=tuple(dict.fromkeys(warnings)),
                validation_passed=False,
                fallback_reason="llm_generation_error",
                model="rag-fallback-gate",
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
                clinical_use_allowed=False,
                patient_facing_allowed=False,
                disclaimer=RESEARCH_RAG_DISCLAIMER,
            )

        # Step 6: Validate citations & medical safety
        val_out = validate_rag_response(raw_answer, built.citations)
        if not val_out.is_valid:
            warnings.extend(val_out.failure_reasons)
            return RagChatResponse(
                success=True,
                mode=request.mode,
                detected_language=detected_lang,
                response_language=resp_lang,
                emergency=False,
                response_type="rag_fallback_validation",
                answer=get_generation_fallback(resp_lang),
                citations=built.citations,
                warnings=tuple(dict.fromkeys(warnings)),
                validation_passed=False,
                fallback_reason="post_generation_validation_failed",
                model="rag-fallback-gate",
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
                clinical_use_allowed=False,
                patient_facing_allowed=False,
                disclaimer=RESEARCH_RAG_DISCLAIMER,
            )

        return RagChatResponse(
            success=True,
            mode=request.mode,
            detected_language=detected_lang,
            response_language=resp_lang,
            emergency=False,
            response_type="rag_grounded_research",
            answer=raw_answer.strip(),
            citations=built.citations,
            warnings=tuple(dict.fromkeys(warnings)),
            validation_passed=True,
            fallback_reason=None,
            model=GEMINI_MODEL,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            clinical_use_allowed=False,
            patient_facing_allowed=False,
            disclaimer=RESEARCH_RAG_DISCLAIMER,
        )
