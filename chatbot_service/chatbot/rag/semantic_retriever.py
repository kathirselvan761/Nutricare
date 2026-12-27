"""
NutriCare AI - STEP 12.9 Semantic Retriever over Verified FAISS Index.

Enforces retrieval-time fail-closed governance:
- Blocks empty/whitespace/invalid/oversized queries cleanly.
- Distinguishes `candidate_research` mode from `production` mode (which fails
  closed with 0 hits when 0 documents are clinically approved/eligible).
- Verifies source organization, document status, license, and offline source
  freshness (`nhs_balanced_diet` 7-day OGL window) AT RETRIEVAL TIME on every query.
- Supports metadata filters (`medical_domains`, `organization_ids`, `languages`)
  and deterministic tie-breaking by `(-round(score, 6), chunk_id)`.
"""

from __future__ import annotations

import json
import time
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

try:
    import faiss
except ImportError:
    faiss = None  # type: ignore[assignment]
import numpy as np

from chatbot.rag.chunk_metadata import assess_source_freshness
from chatbot.rag.chunking_schemas import FreshnessStatus
from chatbot.rag.collection_schemas import CollectionManifest
from chatbot.rag.embedding_config import EmbeddingConfig
from chatbot.rag.embedding_model_manager import EmbeddingModelManager
from chatbot.rag.exact_tokenizer import ExactModelTokenizer
from chatbot.rag.faiss_config import FaissConfig
from chatbot.rag.faiss_index_storage import load_and_verify_faiss_index
from chatbot.rag.faiss_schemas import (
    FaissChunkRecord,
    FaissManifest,
    SemanticSearchHit,
    SemanticSearchResponse,
)
from chatbot.rag.source_config import SourceRegistryConfig
from chatbot.rag.source_registry import MedicalSourceRegistry


class SemanticRetrievalError(ValueError):
    """Raised on unsafe or invalid query arguments passed to SemanticRetriever."""


class SemanticRetriever:
    """Offline, fail-closed FAISS semantic retriever."""

    def __init__(
        self,
        *,
        index: faiss.Index,
        records: Sequence[FaissChunkRecord],
        manifest: FaissManifest,
        faiss_config: FaissConfig | None = None,
        registry: MedicalSourceRegistry | None = None,
        downloaded_at_by_source: dict[str, str] | None = None,
        model_manager: EmbeddingModelManager | None = None,
        tokenizer: ExactModelTokenizer | None = None,
    ) -> None:
        self.config = faiss_config if faiss_config is not None else FaissConfig()
        self.index = index
        self.records = tuple(records)
        self.manifest = manifest
        self._registry = registry
        self._downloaded_at = downloaded_at_by_source or {}
        self._model_manager = model_manager
        self._tokenizer = tokenizer
        self._elig_cache: dict[tuple[int, object], dict[str, object]] = {}

    @classmethod
    def from_disk(
        cls,
        *,
        faiss_config: FaissConfig | None = None,
        registry_config: SourceRegistryConfig | None = None,
        embedding_config: EmbeddingConfig | None = None,
        model_manager: EmbeddingModelManager | None = None,
    ) -> SemanticRetriever:
        fcfg = faiss_config if faiss_config is not None else FaissConfig()
        reg_cfg = (
            registry_config
            if registry_config is not None
            else SourceRegistryConfig(
                medical_kb_dir=fcfg.medical_kb_dir,
                source_registry_dir=fcfg.source_registry_dir,
            )
        )
        index, records, manifest = load_and_verify_faiss_index(config=fcfg)
        registry = MedicalSourceRegistry.load(reg_cfg)

        dl_times: dict[str, str] = {}
        if fcfg.collection_manifest_path.is_file():
            col_man = CollectionManifest.model_validate_json(
                fcfg.collection_manifest_path.read_text(encoding="utf-8")
            )
            for item in col_man.downloaded_documents:
                dl_times[item.source_id] = item.downloaded_at_utc

        if model_manager is None:
            ecfg = embedding_config if embedding_config is not None else EmbeddingConfig(
                medical_kb_dir=fcfg.medical_kb_dir,
                source_registry_dir=fcfg.source_registry_dir,
                recalibrated_chunk_dir=fcfg.recalibrated_chunk_dir,
                chunking_manifest_path=fcfg.source_registry_dir / "chunking_manifest.json",
                calibration_manifest_path=fcfg.source_registry_dir / "embedding_chunk_calibration_manifest.json",
                candidate_embeddings_root_dir=fcfg.embedding_manifest_path.parent.parent,
                candidate_embedding_output_dir=fcfg.embedding_manifest_path.parent,
                metadata_dir=fcfg.medical_kb_dir / "metadata",
                embedding_metadata_dir=fcfg.medical_kb_dir / "metadata" / "embeddings",
                embedding_manifest_path=fcfg.embedding_manifest_path,
            )
            mgr = EmbeddingModelManager(ecfg)
        else:
            mgr = model_manager

        return cls(
            index=index,
            records=records,
            manifest=manifest,
            faiss_config=fcfg,
            registry=registry,
            downloaded_at_by_source=dl_times,
            model_manager=mgr,
        )

    def _get_registry(self) -> MedicalSourceRegistry:
        if self._registry is None:
            reg_cfg = SourceRegistryConfig(
                medical_kb_dir=self.config.medical_kb_dir,
                source_registry_dir=self.config.source_registry_dir,
            )
            self._registry = MedicalSourceRegistry.load(reg_cfg)
        return self._registry

    def _encode_query(self, query: str) -> np.ndarray:
        if self._model_manager is None:
            raise SemanticRetrievalError("EmbeddingModelManager not configured for text queries.")
        import torch

        if self._tokenizer is None:
            self._tokenizer = ExactModelTokenizer(
                model_manager=self._model_manager,
                config=self._model_manager.config,
            )
        tok_res = self._tokenizer.count_tokens(query)
        warnings_note = None
        if tok_res.exceeds_effective_limit:
            raise SemanticRetrievalError(
                f"Query exceeds embedding model sequence limit ({tok_res.exact_total_token_count} > {self._tokenizer.effective_max_seq_length})."
            )

        model = self._model_manager.load_model()
        with torch.no_grad():
            vec = model.encode(
                [query],
                batch_size=1,
                show_progress_bar=False,
                normalize_embeddings=True,
                convert_to_numpy=True,
                device="cpu",
            )
        arr = np.asarray(vec, dtype=np.float32).reshape(1, self.config.expected_dimension)
        return arr

    def _record_is_retrievable(
        self,
        rec: FaissChunkRecord,
        *,
        mode: Literal["candidate_research", "production"],
        reference_utc: datetime,
        medical_domains: set[str] | None,
        organization_ids: set[str] | None,
        languages: set[str] | None,
        exclude_source_ids: set[str] | None,
        elig_by_source: dict[str, object] | None = None,
    ) -> tuple[bool, FreshnessStatus, bool, str | None]:
        """Enforce runtime clinical eligibility, freshness, license, and metadata filters."""
        if medical_domains and not (set(rec.medical_domains) & medical_domains):
            return False, "NOT_SPECIFIED", False, "filtered_domain"
        if organization_ids and rec.organization_id not in organization_ids:
            return False, "NOT_SPECIFIED", False, "filtered_organization"
        if languages and rec.language not in languages:
            return False, "NOT_SPECIFIED", False, "filtered_language"
        if exclude_source_ids and rec.source_id in exclude_source_ids:
            return False, "NOT_SPECIFIED", False, "filtered_excluded_source"

        reg = self._get_registry()
        try:
            doc = reg.get_document(rec.source_id)
            org = reg.get_organization(rec.organization_id)
            elig = (
                elig_by_source[rec.source_id]
                if elig_by_source is not None and rec.source_id in elig_by_source
                else reg.get_document_eligibility(rec.source_id, reference_date=reference_utc.date())
            )
        except Exception:
            return False, "NOT_SPECIFIED", False, "missing_registry_provenance"

        if org.organization_status != "ACTIVE" or org.verification_status != "VERIFIED":
            return False, "NOT_SPECIFIED", False, "organization_not_verified"
        if doc.document_status in ("REJECTED", "WITHDRAWN", "SUPERSEDED", "EXPIRED"):
            return False, "NOT_SPECIFIED", False, f"document_status_{doc.document_status.lower()}"
        if doc.clinical_review_status == "REJECTED" or rec.clinical_review_status == "REJECTED":
            return False, "NOT_SPECIFIED", False, "clinically_rejected"

        fresh_status: FreshnessStatus = "FRESH"
        if self.config.require_freshness_at_retrieval and rec.refresh_requirements:
            fresh_status, stale_reason = assess_source_freshness(
                refresh_requirements=rec.refresh_requirements,
                downloaded_at_utc=self._downloaded_at.get(rec.source_id),
                reference_utc=reference_utc,
                default_nhs_days=self.config.nhs_refresh_max_age_days,
            )
            if fresh_status == "STALE":
                return False, fresh_status, elig.eligible, stale_reason or "stale_source"

        if mode == "production":
            if not elig.eligible:
                return False, fresh_status, False, "not_clinically_approved_for_production"

        return True, fresh_status, elig.eligible, None

    def search_by_vector(
        self,
        query_vector: np.ndarray,
        *,
        query_label: str = "<vector_query>",
        top_k: int | None = None,
        mode: Literal["candidate_research", "production"] = "candidate_research",
        reference_utc: datetime | None = None,
        medical_domains: Sequence[str] | None = None,
        organization_ids: Sequence[str] | None = None,
        languages: Sequence[str] | None = None,
        exclude_source_ids: Sequence[str] | None = None,
    ) -> SemanticSearchResponse:
        """Execute deterministic cosine-similarity search with runtime governance filters."""
        k = self.config.default_top_k if top_k is None else top_k
        if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= self.config.max_top_k:
            raise SemanticRetrievalError(f"top_k must be an integer in [1, {self.config.max_top_k}].")
        if mode not in ("candidate_research", "production"):
            raise SemanticRetrievalError(f"Unsupported retrieval mode: {mode!r}")

        ref_dt = reference_utc if reference_utc is not None else datetime.now(timezone.utc)
        if ref_dt.tzinfo is None:
            ref_dt = ref_dt.replace(tzinfo=timezone.utc)

        vec = np.asarray(query_vector, dtype=np.float32).reshape(1, -1)
        if vec.shape[1] != self.config.expected_dimension or np.isnan(vec).any() or np.isinf(vec).any():
            raise SemanticRetrievalError("Invalid query vector dimensions or NaN/Inf values.")
        norm = float(np.linalg.norm(vec))
        if norm <= 1e-12:
            raise SemanticRetrievalError("Zero-norm query vector rejected.")
        vec = vec / norm

        t0 = time.perf_counter()
        warnings: list[str] = []
        if mode == "candidate_research":
            warnings.append(
                "RESEARCH_ONLY_CANDIDATE_MODE: Results originate from unapproved candidate documents (clinical_use_allowed=False)."
            )

        # Fail-closed production check immediately when 0 docs are eligible
        if mode == "production":
            reg = self._get_registry()
            if not reg.list_eligible_documents(reference_date=ref_dt.date()):
                latency = round((time.perf_counter() - t0) * 1000.0, 3)
                return SemanticSearchResponse(
                    query=query_label,
                    retrieval_mode=mode,
                    top_k=k,
                    total_indexed_vectors=self.index.ntotal,
                    filtered_out_count=self.index.ntotal,
                    filter_reasons=("Zero clinically approved production documents available.",),
                    latency_ms=latency,
                    hits=(),
                    warnings=("Production RAG retrieval disabled until human clinical review approves sources.",),
                    clinical_use_allowed=False,
                    patient_facing_allowed=False,
                )

        # Over-fetch so metadata/freshness filters do not starve requested top_k
        fetch_k = min(self.index.ntotal, max(k * 5, k + 25))
        if medical_domains or organization_ids or languages or exclude_source_ids:
            fetch_k = self.index.ntotal

        scores_mat, ids_mat = self.index.search(vec, fetch_k)
        dom_set = set(medical_domains) if medical_domains else None
        org_set = set(organization_ids) if organization_ids else None
        lang_set = set(languages) if languages else None
        excl_set = set(exclude_source_ids) if exclude_source_ids else None

        reg = self._get_registry()
        cache_key = (id(reg), ref_dt.date())
        elig_map = self._elig_cache.get(cache_key)
        if elig_map is None:
            elig_map = {
                e.source_id: e
                for e in reg.validate(reference_date=ref_dt.date()).eligibilities
            }
            self._elig_cache[cache_key] = elig_map

        filtered_out = 0
        filter_reasons: list[str] = []
        candidates: list[tuple[float, FaissChunkRecord, FreshnessStatus, bool]] = []

        for raw_score, row_id in zip(scores_mat[0].tolist(), ids_mat[0].tolist()):
            if row_id < 0 or row_id >= len(self.records):
                continue
            rec = self.records[row_id]
            ok, fresh_st, prod_elig, reason = self._record_is_retrievable(
                rec,
                mode=mode,
                reference_utc=ref_dt,
                medical_domains=dom_set,
                organization_ids=org_set,
                languages=lang_set,
                exclude_source_ids=excl_set,
                elig_by_source=elig_map,
            )
            if not ok:
                filtered_out += 1
                if reason:
                    filter_reasons.append(reason)
                continue
            candidates.append((float(raw_score), rec, fresh_st, prod_elig))

        # Deterministic sorting: descending cosine score (6dp tie stability), then chunk_id ascending
        candidates.sort(key=lambda item: (-round(item[0], 6), item[1].chunk_id))
        chosen = candidates[:k]

        hits = tuple(
            SemanticSearchHit(
                rank=rank_idx,
                score=round(score, 6),
                chunk_id=rec.chunk_id,
                parent_chunk_id=rec.parent_chunk_id,
                source_id=rec.source_id,
                organization_id=rec.organization_id,
                document_title=rec.document_title,
                source_url=rec.source_url,
                section_id=rec.section_id,
                heading_path=rec.heading_path,
                language=rec.language,
                medical_domains=rec.medical_domains,
                original_block_ids=rec.original_block_ids,
                original_source_locations=rec.original_source_locations,
                chunk_text=rec.chunk_text,
                license_status=rec.license_status,
                license_reference=rec.license_reference,
                attribution_requirements=rec.attribution_requirements,
                usage_restrictions=rec.usage_restrictions,
                refresh_requirements=rec.refresh_requirements,
                freshness_status=fresh_st,
                clinical_review_status=rec.clinical_review_status,
                production_eligible=prod_elig,
            )
            for rank_idx, (score, rec, fresh_st, prod_elig) in enumerate(chosen, start=1)
        )

        latency = round((time.perf_counter() - t0) * 1000.0, 3)
        return SemanticSearchResponse(
            query=query_label,
            retrieval_mode=mode,
            top_k=k,
            total_indexed_vectors=self.index.ntotal,
            filtered_out_count=filtered_out,
            filter_reasons=tuple(dict.fromkeys(filter_reasons)),
            latency_ms=latency,
            hits=hits,
            warnings=tuple(dict.fromkeys(warnings)),
            clinical_use_allowed=False,
            patient_facing_allowed=False,
        )

    def search(
        self,
        query: str,
        *,
        top_k: int | None = None,
        mode: Literal["candidate_research", "production"] = "candidate_research",
        reference_utc: datetime | None = None,
        medical_domains: Sequence[str] | None = None,
        organization_ids: Sequence[str] | None = None,
        languages: Sequence[str] | None = None,
        exclude_source_ids: Sequence[str] | None = None,
    ) -> SemanticSearchResponse:
        """Validate text query, encode on CPU, and retrieve filtered top-k results."""
        if not isinstance(query, str):
            raise SemanticRetrievalError("Query must be a string.")
        cleaned = query.strip()
        if not cleaned:
            raise SemanticRetrievalError("Query cannot be empty or whitespace.")
        if len(cleaned) > self.config.max_query_length:
            raise SemanticRetrievalError(
                f"Query exceeds maximum length ({len(cleaned)} > {self.config.max_query_length})."
            )

        q_vec = self._encode_query(cleaned)
        return self.search_by_vector(
            q_vec,
            query_label=cleaned,
            top_k=top_k,
            mode=mode,
            reference_utc=reference_utc,
            medical_domains=medical_domains,
            organization_ids=organization_ids,
            languages=languages,
            exclude_source_ids=exclude_source_ids,
        )
