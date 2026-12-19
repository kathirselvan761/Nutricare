"""
NutriCare AI - STEP 12.11 Hybrid Medical Retriever (FAISS + BM25 + RRF).

Combines semantic retrieval and lexical BM25 retrieval via Reciprocal Rank
Fusion with configurable query normalization, cross-lingual gloss expansion,
metadata filters, retrieval-time source freshness/clinical eligibility gating,
and post-retrieval validation.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Literal

from chatbot.rag.bm25_config import Bm25Config
from chatbot.rag.bm25_retriever import Bm25Retriever
from chatbot.rag.embedding_config import EmbeddingConfig
from chatbot.rag.embedding_model_manager import EmbeddingModelManager
from chatbot.rag.faiss_config import FaissConfig
from chatbot.rag.hybrid_config import HybridConfig
from chatbot.rag.hybrid_schemas import (
    HybridMetadataFilter,
    HybridSearchHit,
    HybridSearchResponse,
)
from chatbot.rag.metadata_filter import evaluate_record_retrieval_gate
from chatbot.rag.query_processor import QueryProcessor
from chatbot.rag.rank_fusion import reciprocal_rank_fusion
from chatbot.rag.retrieval_validator import validate_hybrid_results
from chatbot.rag.semantic_retriever import SemanticRetriever
from chatbot.rag.source_config import SourceRegistryConfig
from chatbot.rag.source_registry import MedicalSourceRegistry


class HybridRetrievalError(RuntimeError):
    """Raised when hybrid retrieval fails validation or inputs are unsafe."""


class HybridRetriever:
    """Fail-closed hybrid medical retriever combining FAISS + BM25 with RRF."""

    def __init__(
        self,
        *,
        semantic_retriever: SemanticRetriever,
        bm25_retriever: Bm25Retriever,
        hybrid_config: HybridConfig | None = None,
        registry: MedicalSourceRegistry | None = None,
    ) -> None:
        self.config = hybrid_config if hybrid_config is not None else HybridConfig()
        self.semantic_retriever = semantic_retriever
        self.bm25_retriever = bm25_retriever
        self._registry = registry or semantic_retriever._get_registry()
        self.query_processor = QueryProcessor(self.config)
        self._elig_cache: dict[tuple[int, object], dict[str, object]] = {}

    @classmethod
    def from_disk(
        cls,
        *,
        hybrid_config: HybridConfig | None = None,
        faiss_config: FaissConfig | None = None,
        bm25_config: Bm25Config | None = None,
        embedding_config: EmbeddingConfig | None = None,
        registry_config: SourceRegistryConfig | None = None,
        model_manager: EmbeddingModelManager | None = None,
    ) -> HybridRetriever:
        hcfg = hybrid_config if hybrid_config is not None else HybridConfig()
        sem = SemanticRetriever.from_disk(
            faiss_config=faiss_config,
            registry_config=registry_config,
            embedding_config=embedding_config,
            model_manager=model_manager,
        )
        bm25 = Bm25Retriever.from_disk(
            bm25_config=bm25_config,
            registry_config=registry_config,
        )
        return cls(
            semantic_retriever=sem,
            bm25_retriever=bm25,
            hybrid_config=hcfg,
            registry=sem._get_registry(),
        )

    def retrieve(
        self,
        query: str,
        *,
        top_k: int | None = None,
        mode: Literal["candidate_research", "production"] = "candidate_research",
        metadata_filter: HybridMetadataFilter | None = None,
        reference_utc: datetime | None = None,
        use_query_normalization: bool = True,
        use_cross_lingual_gloss: bool = True,
        semantic_weight: float | None = None,
        lexical_weight: float | None = None,
    ) -> HybridSearchResponse:
        k = self.config.default_top_k if top_k is None else top_k
        if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= self.config.max_top_k:
            raise HybridRetrievalError(f"top_k must be in [1, {self.config.max_top_k}].")

        ref_dt = reference_utc if reference_utc is not None else datetime.now(timezone.utc)
        if ref_dt.tzinfo is None:
            ref_dt = ref_dt.replace(tzinfo=timezone.utc)

        t0 = time.perf_counter()
        processed = self.query_processor.process(
            query,
            use_normalization=use_query_normalization,
            use_cross_lingual_gloss=use_cross_lingual_gloss,
        )
        w_sem = self.config.semantic_weight if semantic_weight is None else float(semantic_weight)
        w_lex = self.config.lexical_weight if lexical_weight is None else float(lexical_weight)

        # Fail closed cleanly in production mode when zero approved documents exist
        if mode == "production":
            if not self._registry.list_eligible_documents(reference_date=ref_dt.date()):
                empty_val = validate_hybrid_results((), mode=mode)
                total_ms = round((time.perf_counter() - t0) * 1000.0, 3)
                return HybridSearchResponse(
                    processed_query=processed,
                    retrieval_mode=mode,
                    top_k=k,
                    semantic_candidate_count=0,
                    lexical_candidate_count=0,
                    filtered_out_count=len(self.semantic_retriever.records),
                    filter_reasons=("Zero clinically approved production documents available.",),
                    semantic_latency_ms=0.0,
                    lexical_latency_ms=0.0,
                    total_latency_ms=total_ms,
                    hits=(),
                    validation=empty_val,
                    warnings=("Production retrieval disabled until human clinical review approves sources.",),
                    clinical_use_allowed=False,
                    patient_facing_allowed=False,
                )

        pool_k = min(
            max(k * 3, self.config.candidate_pool_k),
            self.semantic_retriever.config.max_top_k,
            self.bm25_retriever.config.max_top_k,
        )
        doms = metadata_filter.medical_domains if metadata_filter and metadata_filter.medical_domains else None
        orgs = metadata_filter.organization_ids if metadata_filter and metadata_filter.organization_ids else None
        langs = metadata_filter.languages if metadata_filter and metadata_filter.languages else None
        excl = metadata_filter.exclude_source_ids if metadata_filter and metadata_filter.exclude_source_ids else None

        sem_res = (
            self.semantic_retriever.search(
                processed.semantic_query,
                top_k=pool_k,
                mode=mode,
                reference_utc=ref_dt,
                medical_domains=doms,
                organization_ids=orgs,
                languages=langs,
                exclude_source_ids=excl,
            )
            if w_sem > 0.0
            else None
        )
        lex_res = (
            self.bm25_retriever.search(
                processed.lexical_query,
                top_k=pool_k,
                mode=mode,
                reference_utc=ref_dt,
                medical_domains=doms,
                organization_ids=orgs,
                languages=langs,
                exclude_source_ids=excl,
            )
            if w_lex > 0.0
            else None
        )

        sem_hits = sem_res.hits if sem_res is not None else ()
        lex_hits = lex_res.hits if lex_res is not None else ()
        fused = reciprocal_rank_fusion(
            semantic_hits=sem_hits,
            lexical_hits=lex_hits,
            rrf_k=self.config.rrf_k,
            semantic_weight=w_sem,
            lexical_weight=w_lex,
        )

        min_fus = metadata_filter.min_fusion_score if metadata_filter else self.config.min_fusion_score
        cache_key = (id(self._registry), ref_dt.date())
        elig_map = self._elig_cache.get(cache_key)
        if elig_map is None:
            elig_map = {
                e.source_id: e
                for e in self._registry.validate(reference_date=ref_dt.date()).eligibilities
            }
            self._elig_cache[cache_key] = elig_map
        dl_times = self.semantic_retriever._downloaded_at or self.bm25_retriever._downloaded_at

        filtered_out = max(
            sem_res.filtered_out_count if sem_res else 0,
            lex_res.filtered_out_count if lex_res else 0,
        )
        reasons = list(sem_res.filter_reasons if sem_res else ()) + list(lex_res.filter_reasons if lex_res else ())
        final_hits: list[HybridSearchHit] = []

        for cid, f_score, s_score, l_score, s_hit, l_hit in fused:
            if f_score < min_fus:
                filtered_out += 1
                reasons.append("below_min_fusion_score")
                continue
            ref = s_hit if s_hit is not None else l_hit
            assert ref is not None
            ok, fresh_st, prod_elig, gate_reason = evaluate_record_retrieval_gate(
                source_id=ref.source_id,
                organization_id=ref.organization_id,
                language=ref.language,
                medical_domains=ref.medical_domains,
                license_status=ref.license_status,
                license_reference=ref.license_reference,
                refresh_requirements=ref.refresh_requirements,
                clinical_review_status=ref.clinical_review_status,
                downloaded_at_by_source=dl_times,
                registry=self._registry,
                elig_by_source=elig_map,
                mode=mode,
                reference_utc=ref_dt,
                metadata_filter=metadata_filter,
                nhs_refresh_days=self.config.nhs_refresh_max_age_days,
            )
            if not ok:
                filtered_out += 1
                if gate_reason:
                    reasons.append(gate_reason)
                continue

            sec_heading = ref.heading_path[-1] if ref.heading_path else ref.document_title
            final_hits.append(
                HybridSearchHit(
                    chunk_id=ref.chunk_id,
                    parent_chunk_id=ref.parent_chunk_id,
                    document_id=ref.source_id,
                    document_title=ref.document_title,
                    source_organization=ref.organization_id,
                    source_url=ref.source_url,
                    section_heading=sec_heading,
                    heading_path=ref.heading_path,
                    retrieved_content=ref.chunk_text,
                    semantic_score=round(s_score, 6),
                    lexical_score=round(l_score, 6),
                    fusion_score=round(f_score, 8),
                    retrieval_rank=len(final_hits) + 1,
                    source_license=ref.license_status,
                    license_reference=ref.license_reference,
                    source_freshness_status=fresh_st,
                    clinical_review_status=ref.clinical_review_status,
                    production_eligibility=prod_elig,
                    language=ref.language,
                    medical_domains=ref.medical_domains,
                    original_block_ids=ref.original_block_ids,
                    original_source_locations=ref.original_source_locations,
                    attribution_requirements=ref.attribution_requirements,
                    usage_restrictions=ref.usage_restrictions,
                    matched_in_semantic=s_hit is not None,
                    matched_in_lexical=l_hit is not None,
                )
            )
            if len(final_hits) >= k:
                break

        validation = validate_hybrid_results(final_hits, mode=mode)
        if not validation.is_valid:
            raise HybridRetrievalError(
                "Hybrid retrieval response failed safety validation: " + "; ".join(validation.failure_reasons)
            )

        warnings = list(processed.warnings)
        if mode == "candidate_research":
            warnings.append(
                "RESEARCH_ONLY_CANDIDATE_MODE: Retrieved medical chunks are unapproved candidates (clinical_use_allowed=False)."
            )

        total_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return HybridSearchResponse(
            processed_query=processed,
            retrieval_mode=mode,
            top_k=k,
            semantic_candidate_count=len(sem_hits),
            lexical_candidate_count=len(lex_hits),
            filtered_out_count=filtered_out,
            filter_reasons=tuple(dict.fromkeys(reasons)),
            semantic_latency_ms=sem_res.latency_ms if sem_res else 0.0,
            lexical_latency_ms=lex_res.latency_ms if lex_res else 0.0,
            total_latency_ms=total_ms,
            hits=tuple(final_hits),
            validation=validation,
            warnings=tuple(dict.fromkeys(warnings)),
            clinical_use_allowed=False,
            patient_facing_allowed=False,
        )
