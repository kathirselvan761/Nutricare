"""
NutriCare AI - STEP 12.10 BM25 Lexical Retriever & Pipeline.

Provides deterministic lexical retrieval preserving medical numbers, units,
inequalities, negations, Tamil words, and Tanglish terms while enforcing
retrieval-time governance (source freshness, organization/doc status, metadata
filters, and fail-closed production blocking).
"""

from __future__ import annotations

import time
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from chatbot.rag.bm25_config import Bm25Config
from chatbot.rag.bm25_index_builder import build_bm25_index_and_records
from chatbot.rag.bm25_index_storage import (
    load_and_verify_bm25_index,
    save_bm25_index,
)
from chatbot.rag.bm25_schemas import (
    Bm25ChunkRecord,
    Bm25Manifest,
    Bm25SerializedIndex,
    Bm25ValidationResult,
    LexicalSearchHit,
    LexicalSearchResponse,
)
from chatbot.rag.bm25_validator import score_bm25_corpus, validate_bm25_index
from chatbot.rag.chunk_metadata import assess_source_freshness
from chatbot.rag.chunking_schemas import FreshnessStatus
from chatbot.rag.collection_schemas import CollectionManifest
from chatbot.rag.medical_tokenizer import tokenize_medical_text
from chatbot.rag.organization_verifier import _atomic_write_json
from chatbot.rag.source_config import SourceRegistryConfig
from chatbot.rag.source_registry import MedicalSourceRegistry


class Bm25RetrievalError(ValueError):
    """Raised on invalid query inputs passed to Bm25Retriever."""


class Bm25PipelineError(RuntimeError):
    """Raised when BM25 index build or validation fails."""


class Bm25Retriever:
    """Offline, deterministic, fail-closed BM25 lexical retriever."""

    def __init__(
        self,
        *,
        bm25_data: Bm25SerializedIndex,
        records: Sequence[Bm25ChunkRecord],
        manifest: Bm25Manifest,
        bm25_config: Bm25Config | None = None,
        registry: MedicalSourceRegistry | None = None,
        downloaded_at_by_source: dict[str, str] | None = None,
    ) -> None:
        self.config = bm25_config if bm25_config is not None else Bm25Config()
        self.bm25_data = bm25_data
        self.records = tuple(records)
        self.manifest = manifest
        self._registry = registry
        self._downloaded_at = downloaded_at_by_source or {}
        self._elig_cache: dict[tuple[int, object], dict[str, object]] = {}

    @classmethod
    def from_disk(
        cls,
        *,
        bm25_config: Bm25Config | None = None,
        registry_config: SourceRegistryConfig | None = None,
    ) -> Bm25Retriever:
        bcfg = bm25_config if bm25_config is not None else Bm25Config()
        reg_cfg = (
            registry_config
            if registry_config is not None
            else SourceRegistryConfig(
                medical_kb_dir=bcfg.medical_kb_dir,
                source_registry_dir=bcfg.source_registry_dir,
            )
        )
        bm25_data, records, manifest = load_and_verify_bm25_index(config=bcfg)
        registry = MedicalSourceRegistry.load(reg_cfg)
        dl_times: dict[str, str] = {}
        if bcfg.collection_manifest_path.is_file():
            col_man = CollectionManifest.model_validate_json(
                bcfg.collection_manifest_path.read_text(encoding="utf-8")
            )
            for item in col_man.downloaded_documents:
                dl_times[item.source_id] = item.downloaded_at_utc

        return cls(
            bm25_data=bm25_data,
            records=records,
            manifest=manifest,
            bm25_config=bcfg,
            registry=registry,
            downloaded_at_by_source=dl_times,
        )

    def _get_registry(self) -> MedicalSourceRegistry:
        if self._registry is None:
            reg_cfg = SourceRegistryConfig(
                medical_kb_dir=self.config.medical_kb_dir,
                source_registry_dir=self.config.source_registry_dir,
            )
            self._registry = MedicalSourceRegistry.load(reg_cfg)
        return self._registry

    def _record_is_retrievable(
        self,
        rec: Bm25ChunkRecord,
        *,
        mode: Literal["candidate_research", "production"],
        reference_utc: datetime,
        medical_domains: set[str] | None,
        organization_ids: set[str] | None,
        languages: set[str] | None,
        exclude_source_ids: set[str] | None,
        elig_by_source: dict[str, object] | None = None,
    ) -> tuple[bool, FreshnessStatus, bool, str | None]:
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

        if mode == "production" and not elig.eligible:
            return False, fresh_status, False, "not_clinically_approved_for_production"

        return True, fresh_status, elig.eligible, None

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
    ) -> LexicalSearchResponse:
        if not isinstance(query, str):
            raise Bm25RetrievalError("Query must be a string.")
        cleaned = query.strip()
        if not cleaned:
            raise Bm25RetrievalError("Query cannot be empty or whitespace.")
        if len(cleaned) > self.config.max_query_length:
            raise Bm25RetrievalError(f"Query exceeds max_query_length ({self.config.max_query_length}).")

        k = self.config.default_top_k if top_k is None else top_k
        if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= self.config.max_top_k:
            raise Bm25RetrievalError(f"top_k must be an integer in [1, {self.config.max_top_k}].")
        if mode not in ("candidate_research", "production"):
            raise Bm25RetrievalError(f"Unsupported retrieval mode: {mode!r}")

        ref_dt = reference_utc if reference_utc is not None else datetime.now(timezone.utc)
        if ref_dt.tzinfo is None:
            ref_dt = ref_dt.replace(tzinfo=timezone.utc)

        q_tokens = tokenize_medical_text(cleaned)
        if not q_tokens:
            q_tokens = [w.casefold() for w in cleaned.split() if w.strip()]

        t0 = time.perf_counter()
        warnings: list[str] = []
        if mode == "candidate_research":
            warnings.append(
                "RESEARCH_ONLY_CANDIDATE_MODE: Lexical results originate from unapproved candidate documents (clinical_use_allowed=False)."
            )

        if mode == "production":
            reg = self._get_registry()
            if not reg.list_eligible_documents(reference_date=ref_dt.date()):
                latency = round((time.perf_counter() - t0) * 1000.0, 3)
                return LexicalSearchResponse(
                    query=cleaned,
                    normalized_tokens=tuple(q_tokens),
                    retrieval_mode=mode,
                    top_k=k,
                    total_indexed_documents=len(self.records),
                    filtered_out_count=len(self.records),
                    filter_reasons=("Zero clinically approved production documents available.",),
                    latency_ms=latency,
                    hits=(),
                    warnings=("Production RAG retrieval disabled until human clinical review approves sources.",),
                    clinical_use_allowed=False,
                    patient_facing_allowed=False,
                )

        scores = score_bm25_corpus(self.bm25_data, q_tokens)
        dom_set = set(medical_domains) if medical_domains else None
        org_set = set(organization_ids) if organization_ids else None
        lang_set = set(languages) if languages else None
        excl_set = set(exclude_source_ids) if exclude_source_ids else None
        q_tok_set = set(q_tokens)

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
        candidates: list[tuple[float, Bm25ChunkRecord, FreshnessStatus, bool, tuple[str, ...]]] = []

        for idx, score_val in enumerate(scores.tolist()):
            if score_val <= 0.0:
                continue
            rec = self.records[idx]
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
            matched = tuple(sorted(q_tok_set & set(self.bm25_data.doc_term_freqs[idx].keys())))
            candidates.append((float(score_val), rec, fresh_st, prod_elig, matched))

        candidates.sort(key=lambda item: (-round(item[0], 6), item[1].chunk_id))
        chosen = candidates[:k]

        hits = tuple(
            LexicalSearchHit(
                rank=rank_idx,
                score=round(sc, 6),
                matched_terms=matched,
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
            for rank_idx, (sc, rec, fresh_st, prod_elig, matched) in enumerate(chosen, start=1)
        )

        latency = round((time.perf_counter() - t0) * 1000.0, 3)
        return LexicalSearchResponse(
            query=cleaned,
            normalized_tokens=tuple(q_tokens),
            retrieval_mode=mode,
            top_k=k,
            total_indexed_documents=len(self.records),
            filtered_out_count=filtered_out,
            filter_reasons=tuple(dict.fromkeys(filter_reasons)),
            latency_ms=latency,
            hits=hits,
            warnings=tuple(dict.fromkeys(warnings)),
            clinical_use_allowed=False,
            patient_facing_allowed=False,
        )


class Bm25IndexPipeline:
    """Offline, fail-closed pipeline constructing `candidate_bm25.json`."""

    def __init__(self, *, bm25_config: Bm25Config | None = None) -> None:
        self.bm25_config = bm25_config if bm25_config is not None else Bm25Config()

    def run(
        self,
        *,
        reports_dir: Path | None = None,
        generated_at_utc: str | None = None,
    ) -> tuple[Bm25Manifest, Bm25ValidationResult]:
        cfg = self.bm25_config
        bm25_data, records = build_bm25_index_and_records(bm25_config=cfg)
        validation = validate_bm25_index(bm25_data=bm25_data, records=records, config=cfg)
        if not validation.is_valid:
            raise Bm25PipelineError(
                "BM25 index failed validation: " + "; ".join(validation.failure_reasons)
            )

        now_iso = generated_at_utc or datetime.now(timezone.utc).isoformat()
        manifest = save_bm25_index(
            bm25_data=bm25_data,
            records=records,
            config=cfg,
            generated_at_utc=now_iso,
        )

        if reports_dir is not None:
            reports_dir.mkdir(parents=True, exist_ok=True)
            _atomic_write_json(
                reports_dir / "bm25_index_report.json",
                {
                    "schema_version": cfg.schema_version,
                    "generated_at_utc": now_iso,
                    "manifest": manifest.model_dump(mode="json"),
                    "validation": validation.model_dump(mode="json"),
                    "clinical_use_allowed": False,
                    "patient_facing_allowed": False,
                },
            )

        return manifest, validation
