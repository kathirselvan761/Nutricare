"""
NutriCare AI - Offline Candidate Medical Text Embedding Pipeline.

Orchestrates:
1. Loading source registry, STEP 12.7 chunking manifest, and STEP 12.5 collection manifest.
2. Verified local model verification (`local_files_only=True`, `trust_remote_code=False`, safetensors only).
3. Exact tokenizer calibration on all original STEP 12.7 candidate chunks BEFORE inference.
4. Safe structure-preserving recalibration into `chunks/embedding_calibrated_candidate_review/`.
5. Fail-closed per-document permission, NHS 7-day freshness, and cryptographic hash validation.
6. Local CPU batch embedding generation (`float32`, L2-normalized, zero truncation).
7. Numerical & governance validation, safe non-pickle storage (`.npy`, `.jsonl`, manifest),
   per-document metadata persistence, and audit/smoke evaluation reporting.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from chatbot.rag.chunking_config import ChunkingConfig
from chatbot.rag.chunking_schemas import (
    ChunkingManifest,
    CleaningResult,
    MedicalTextChunk,
)
from chatbot.rag.collection_config import CollectionConfig
from chatbot.rag.collection_schemas import CandidateMedicalDocument, CollectionManifest
from chatbot.rag.embedding_config import (
    EMBEDDING_SCHEMA_VERSION,
    EmbeddingConfig,
    resolve_embedding_metadata_path,
    resolve_recalibrated_chunk_path,
)
from chatbot.rag.embedding_generator import (
    EmbeddingGenerationStats,
    generate_candidate_embeddings,
)
from chatbot.rag.embedding_input_validator import validate_embedding_inputs_for_document
from chatbot.rag.embedding_model_manager import EmbeddingModelManager
from chatbot.rag.embedding_schemas import (
    CalibrationManifest,
    DocumentCalibrationEntry,
    EmbeddingDocumentInventoryEntry,
    EmbeddingPipelineResult,
    EmbeddingQualityResult,
    EmbeddingStorageManifest,
    EmbeddingSummary,
    EmbeddingVectorMetadata,
    RecalibratedMedicalChunk,
)
from chatbot.rag.embedding_storage import save_candidate_embeddings
from chatbot.rag.embedding_validator import (
    compute_vector_sha256,
    validate_embedding_matrix_and_metadata,
    verify_repeated_inference_consistency,
)
from chatbot.rag.exact_tokenizer import (
    ExactModelTokenizer,
    calibrate_candidate_chunks,
)
from chatbot.rag.chunk_recalibrator import recalibrate_document_chunks
from chatbot.rag.organization_verifier import _atomic_write_json
from chatbot.rag.source_config import SourceRegistryConfig
from chatbot.rag.source_registry import MedicalSourceRegistry
from chatbot.rag.source_validator import compute_file_sha256


class EmbeddingPipelineError(RuntimeError):
    """Raised when mandatory prerequisites or embedding validation checks fail."""


class EmbeddingPipeline:
    """Fail-closed, offline, idempotent local candidate embedding pipeline."""

    def __init__(
        self,
        *,
        registry_config: SourceRegistryConfig | None = None,
        collection_config: CollectionConfig | None = None,
        chunking_config: ChunkingConfig | None = None,
        embedding_config: EmbeddingConfig | None = None,
        model_manager: EmbeddingModelManager | None = None,
        tokenizer: ExactModelTokenizer | None = None,
    ) -> None:
        self.registry_config = (
            registry_config if registry_config is not None else SourceRegistryConfig()
        )
        if collection_config is not None:
            self.collection_config = collection_config
        elif registry_config is not None:
            self.collection_config = CollectionConfig(
                medical_kb_dir=self.registry_config.medical_kb_dir,
                source_registry_dir=self.registry_config.source_registry_dir,
            )
        else:
            self.collection_config = CollectionConfig()

        if chunking_config is not None:
            self.chunking_config = chunking_config
        elif registry_config is not None:
            kb = self.registry_config.medical_kb_dir
            self.chunking_config = ChunkingConfig(
                medical_kb_dir=kb,
                raw_dir=kb / "raw",
                metadata_dir=kb / "metadata",
                processed_dir=kb / "processed",
                candidate_review_dir=kb / "processed" / "candidate_review",
                cleaned_candidate_review_dir=kb / "processed" / "cleaned_candidate_review",
                chunks_root_dir=kb / "chunks",
                chunks_candidate_review_dir=kb / "chunks" / "candidate_review",
                extraction_metadata_dir=kb / "metadata" / "extraction",
                chunking_metadata_dir=kb / "metadata" / "chunking",
                source_registry_dir=self.registry_config.source_registry_dir,
                extraction_manifest_path=self.registry_config.source_registry_dir / "extraction_manifest.json",
                chunking_manifest_path=self.registry_config.source_registry_dir / "chunking_manifest.json",
            )
        else:
            self.chunking_config = ChunkingConfig()

        self.embedding_config = (
            embedding_config if embedding_config is not None else EmbeddingConfig()
        )
        self.model_manager = (
            model_manager
            if model_manager is not None
            else EmbeddingModelManager(self.embedding_config)
        )
        self._injected_tokenizer = tokenizer

    def _load_candidate_metadata(self, source_id: str) -> CandidateMedicalDocument | None:
        mpath = self.embedding_config.metadata_dir / f"{source_id}.json"
        if not mpath.is_file():
            return None
        raw = json.loads(mpath.read_text(encoding="utf-8"))
        return CandidateMedicalDocument(
            discovery=raw["discovery"],
            license_evidence=raw["license_evidence"],
            usage_permission=raw["usage_permission"],
            source_authenticity_verified=raw.get("download_result", {}).get("status") == "DOWNLOADED",
            clinical_review_status=raw.get("clinical_review_status", "PENDING"),
            ingestion_allowed=raw.get("ingestion_allowed", False),
            patient_facing_allowed=raw.get("patient_facing_allowed", False),
        )

    def run(
        self,
        *,
        reference_utc: datetime | None = None,
        calibration_report_path: Path | None = None,
    ) -> tuple[EmbeddingPipelineResult, EmbeddingGenerationStats]:
        """
        Execute calibration, recalibration, validation, local CPU embedding,
        matrix verification, and atomic persistence cleanly.
        """
        cfg = self.embedding_config
        now_dt = reference_utc if reference_utc is not None else datetime.now(timezone.utc)
        now_iso = now_dt.isoformat()

        if not cfg.chunking_manifest_path.is_file():
            raise FileNotFoundError(
                f"Required chunking_manifest.json not found: {cfg.chunking_manifest_path}"
            )

        chunk_manifest = ChunkingManifest.model_validate_json(
            cfg.chunking_manifest_path.read_text(encoding="utf-8")
        )
        dl_time_by_id: dict[str, str] = {}
        if self.collection_config.collection_manifest_path.is_file():
            col_manifest = CollectionManifest.model_validate_json(
                self.collection_config.collection_manifest_path.read_text(encoding="utf-8")
            )
            for dl in col_manifest.downloaded_documents:
                dl_time_by_id[dl.source_id] = dl.downloaded_at_utc

        registry = MedicalSourceRegistry.load(self.registry_config)
        orgs_by_id = {o.organization_id: o for o in registry.list_organizations()}
        docs_by_id = {d.source_id: d for d in registry.list_documents()}

        model_info = self.model_manager.verify_local_model()
        tokenizer = (
            self._injected_tokenizer
            if self._injected_tokenizer is not None
            else ExactModelTokenizer(model_manager=self.model_manager, config=cfg)
        )

        # Stage 1: Load original candidate chunks from STEP 12.7 isolated candidate_review/
        orig_chunks_by_doc: dict[str, list[MedicalTextChunk]] = {}
        all_orig_chunks: list[MedicalTextChunk] = []
        for entry in chunk_manifest.inventory:
            if entry.chunk_count <= 0 or not entry.output_filename:
                continue
            cpath = cfg.candidate_chunk_dir / entry.output_filename
            if not cpath.is_file():
                raise EmbeddingPipelineError(f"Missing STEP 12.7 chunk file: {cpath}")
            payload = json.loads(cpath.read_text(encoding="utf-8"))
            doc_chunks = [MedicalTextChunk(**c) for c in payload["chunks"]]
            orig_chunks_by_doc[entry.source_id] = doc_chunks
            all_orig_chunks.extend(doc_chunks)

        # Stage 2: Exact tokenizer calibration report BEFORE any embedding generation
        calibrate_candidate_chunks(
            all_orig_chunks,
            tokenizer,
            report_path=calibration_report_path,
        )

        cfg.recalibrated_chunk_dir.mkdir(parents=True, exist_ok=True)
        cfg.embedding_metadata_dir.mkdir(parents=True, exist_ok=True)

        cal_doc_entries: list[DocumentCalibrationEntry] = []
        inventory_entries: list[EmbeddingDocumentInventoryEntry] = []
        permitted_recal_chunks: list[RecalibratedMedicalChunk] = []
        permitted_doc_ids: set[str] = set()
        recal_by_doc: dict[str, list[RecalibratedMedicalChunk]] = {}
        total_recal_chunks = 0
        total_req_recal = 0
        total_split_ok = 0
        total_tech_review = 0
        total_blocked_chunks = 0
        docs_permitted = 0
        docs_blocked = 0

        for entry in chunk_manifest.inventory:
            sid = entry.source_id
            if entry.final_technical_quality_status != "PASS" or sid not in orig_chunks_by_doc:
                docs_blocked += 1
                inventory_entries.append(
                    EmbeddingDocumentInventoryEntry(
                        source_id=sid,
                        organization_id=entry.organization_id,
                        document_title=entry.document_title,
                        original_chunk_count=entry.chunk_count,
                        embedding_permission_status=entry.cleaning_permission,
                        source_freshness_status=entry.source_freshness_status,
                        oversized_chunk_count=0,
                        recalibrated_chunk_count=0,
                        final_embedded_chunk_count=0,
                        excluded_chunk_count=entry.chunk_count,
                        source_coverage_ratio=0.0,
                        clinical_review_status=entry.clinical_review_status,
                        ingestion_allowed=False,
                        patient_facing_allowed=False,
                        notes=entry.exclusion_or_failure_reasons or ("Excluded upstream in STEP 12.7.",),
                    )
                )
                continue

            doc_orig_chunks = orig_chunks_by_doc[sid]
            cleaned_map = {}
            cleaned_path = self.chunking_config.cleaned_candidate_review_dir / f"{sid}.json"
            if cleaned_path.is_file():
                clean_res = CleaningResult.model_validate_json(cleaned_path.read_text(encoding="utf-8"))
                cleaned_map = {b.block_id: b for b in clean_res.cleaned_blocks}

            recal_chunks, doc_cal_entry = recalibrate_document_chunks(
                original_chunks=doc_orig_chunks,
                tokenizer=tokenizer,
                cleaned_blocks_by_id=cleaned_map,
                config=cfg,
            )
            cal_doc_entries.append(doc_cal_entry)
            total_recal_chunks += len(recal_chunks)
            total_req_recal += doc_cal_entry.oversized_original_chunks
            total_split_ok += doc_cal_entry.chunks_split_successfully
            total_tech_review += doc_cal_entry.chunks_flagged_review_required

            # Persist isolated calibrated candidate chunk JSON
            recal_out_path = resolve_recalibrated_chunk_path(
                sid, recalibrated_dir=cfg.recalibrated_chunk_dir
            )
            _atomic_write_json(
                recal_out_path,
                {
                    "schema_version": EMBEDDING_SCHEMA_VERSION,
                    "source_id": sid,
                    "model_repository": cfg.model_repository,
                    "model_revision": cfg.model_revision,
                    "effective_model_seq_length": tokenizer.effective_max_seq_length,
                    "recalibrated_chunk_count": len(recal_chunks),
                    "clinical_review_status": recal_chunks[0].clinical_review_status if recal_chunks else "PENDING",
                    "ingestion_allowed": False,
                    "patient_facing_allowed": False,
                    "chunks": [c.model_dump(mode="json") for c in recal_chunks],
                },
            )

            # Fail-closed input validation before inference
            reg_doc = docs_by_id.get(sid)
            org = orgs_by_id.get(reg_doc.organization_id) if reg_doc else None
            cand_meta = self._load_candidate_metadata(sid)

            raw_sha_actual: str | None = None
            ext_sha_actual: str | None = None
            if reg_doc and reg_doc.local_file_path:
                raw_path = self.registry_config.medical_kb_dir / reg_doc.local_file_path
                if raw_path.is_file():
                    raw_sha_actual = compute_file_sha256(raw_path)
            ext_path = self.chunking_config.candidate_review_dir / f"{sid}.json"
            if ext_path.is_file():
                ext_sha_actual = compute_file_sha256(ext_path)

            orig_by_id = {c.chunk_id: c for c in doc_orig_chunks}
            doc_permitted, doc_excluded, val_res = validate_embedding_inputs_for_document(
                source_id=sid,
                recalibrated_chunks=recal_chunks,
                original_chunks_by_id=orig_by_id,
                registry_doc=reg_doc,
                organization=org,
                policy=registry.policy,
                candidate_meta=cand_meta,
                downloaded_at_utc=dl_time_by_id.get(sid),
                raw_file_sha256_actual=raw_sha_actual,
                extracted_doc_sha256_actual=ext_sha_actual,
                tokenizer=tokenizer,
                config=cfg,
                reference_utc=now_dt,
            )

            if not val_res.is_permitted:
                docs_blocked += 1
                total_blocked_chunks += len(recal_chunks)
                inventory_entries.append(
                    EmbeddingDocumentInventoryEntry(
                        source_id=sid,
                        organization_id=entry.organization_id,
                        document_title=entry.document_title,
                        original_chunk_count=len(doc_orig_chunks),
                        embedding_permission_status="BLOCKED",
                        source_freshness_status=val_res.freshness_status,
                        oversized_chunk_count=doc_cal_entry.oversized_original_chunks,
                        recalibrated_chunk_count=len(recal_chunks),
                        final_embedded_chunk_count=0,
                        excluded_chunk_count=len(recal_chunks),
                        source_coverage_ratio=0.0,
                        clinical_review_status=entry.clinical_review_status,
                        ingestion_allowed=False,
                        patient_facing_allowed=False,
                        notes=val_res.excluded_reasons,
                    )
                )
                continue

            docs_permitted += 1
            permitted_doc_ids.add(sid)
            recal_by_doc[sid] = list(doc_permitted)
            permitted_recal_chunks.extend(doc_permitted)
            total_blocked_chunks += val_res.excluded_chunk_count

            covered_blocks = {bid for c in doc_permitted for bid in c.original_block_ids}
            parent_blocks = {bid for c in doc_orig_chunks for bid in c.original_block_ids}
            doc_cov = round(len(covered_blocks & parent_blocks) / len(parent_blocks), 4) if parent_blocks else 1.0

            inventory_entries.append(
                EmbeddingDocumentInventoryEntry(
                    source_id=sid,
                    organization_id=entry.organization_id,
                    document_title=entry.document_title,
                    original_chunk_count=len(doc_orig_chunks),
                    embedding_permission_status="VERIFIED_ALLOWED",
                    source_freshness_status=val_res.freshness_status,
                    oversized_chunk_count=doc_cal_entry.oversized_original_chunks,
                    recalibrated_chunk_count=len(recal_chunks),
                    final_embedded_chunk_count=len(doc_permitted),
                    excluded_chunk_count=val_res.excluded_chunk_count,
                    source_coverage_ratio=doc_cov,
                    clinical_review_status=doc_permitted[0].clinical_review_status,
                    ingestion_allowed=False,
                    patient_facing_allowed=False,
                    notes=val_res.excluded_reasons,
                )
            )

        cal_manifest = CalibrationManifest(
            schema_version=EMBEDDING_SCHEMA_VERSION,
            generated_at_utc=now_iso,
            recalibration_version=cfg.recalibration_version,
            model_repository=cfg.model_repository,
            model_revision=cfg.model_revision,
            effective_model_seq_length=tokenizer.effective_max_seq_length,
            special_token_overhead=tokenizer.special_token_overhead,
            effective_content_token_limit=tokenizer.effective_content_token_limit,
            recalibrated_chunk_dir="chunks/embedding_calibrated_candidate_review",
            original_documents_inspected=len(cal_doc_entries),
            original_chunks_inspected=len(all_orig_chunks),
            chunks_requiring_recalibration=total_req_recal,
            chunks_successfully_recalibrated=total_split_ok,
            chunks_requiring_technical_review=total_tech_review,
            final_calibrated_chunks=total_recal_chunks,
            final_embeddable_chunks=len(permitted_recal_chunks),
            max_final_exact_token_count=max((c.exact_total_token_count for c in permitted_recal_chunks), default=0),
            silent_truncation_detected=False,
            documents=tuple(cal_doc_entries),
            clinical_use_allowed=False,
            patient_facing_allowed=False,
        )
        _atomic_write_json(cfg.calibration_manifest_path, cal_manifest.model_dump(mode="json"))

        # Stage 3: Local CPU Embedding Generation (only for permitted PASS calibrated chunks)
        matrix, gen_stats = generate_candidate_embeddings(
            permitted_recal_chunks,
            model_manager=self.model_manager,
            tokenizer=tokenizer,
            config=cfg,
            blocked_chunk_count=total_blocked_chunks,
        )

        if len(permitted_recal_chunks) == 0:
            blocked_quality = EmbeddingQualityResult(
                quality_status="BLOCKED",
                is_valid=False,
                checks=(("permitted_inputs_available", False),),
                vector_count=0,
                embedding_dimension=cfg.expected_dimension,
                matrix_dtype="float32",
                nan_vector_count=0,
                inf_vector_count=0,
                zero_vector_count=0,
                min_l2_norm=0.0,
                max_l2_norm=0.0,
                duplicate_embedding_ids=0,
                suspicious_identical_vector_pairs=0,
                warnings=("Zero permitted candidate chunks remained after permission/freshness/calibration gates.",),
                failure_reasons=("No permitted chunks eligible for candidate embedding generation.",),
                clinical_approval_granted=False,
                ingestion_allowed=False,
                patient_facing_allowed=False,
            )
            summary = EmbeddingSummary(
                documents_inspected=len(chunk_manifest.inventory),
                documents_permitted=0,
                documents_blocked=docs_blocked,
                original_chunks_inspected=len(all_orig_chunks),
                chunks_permitted=0,
                chunks_requiring_recalibration=total_req_recal,
                chunks_successfully_recalibrated=total_split_ok,
                chunks_requiring_technical_review=total_tech_review,
                final_calibrated_chunks=total_recal_chunks,
                successfully_embedded_chunks=0,
                failed_embeddings=0,
                embedding_matrix_shape=(0, cfg.expected_dimension),
                embedding_dimension=cfg.expected_dimension,
                embedding_dtype="float32",
                total_embedding_storage_bytes=0,
                overall_source_coverage_ratio=0.0,
                batch_size_used=cfg.batch_size,
                execution_device="cpu",
                pending_clinical_reviews=0,
                approved_clinical_reviews=0,
                production_eligible_documents=0,
                production_eligible_chunks=0,
                production_eligible_embeddings=0,
                clinical_use_allowed=False,
                patient_facing_allowed=False,
            )
            res = EmbeddingPipelineResult(
                schema_version=EMBEDDING_SCHEMA_VERSION,
                generated_at_utc=now_iso,
                model_repository=cfg.model_repository,
                model_revision=cfg.model_revision,
                summary=summary,
                quality_result=blocked_quality,
                storage_manifest=None,
                calibration_manifest=cal_manifest,
                inventory=tuple(inventory_entries),
            )
            return res, gen_stats

        # Build row-aligned vector metadata
        vec_metas: list[EmbeddingVectorMetadata] = []
        chunk_texts: list[str] = []
        metas_by_doc: dict[str, list[EmbeddingVectorMetadata]] = {}

        for row_idx, rc in enumerate(permitted_recal_chunks):
            vec_sha = compute_vector_sha256(matrix[row_idx])
            emb_id = f"{rc.source_id}_emb_{row_idx:04d}_{vec_sha[:8]}"
            vm = EmbeddingVectorMetadata(
                embedding_id=emb_id,
                original_chunk_id=rc.parent_chunk_id,
                recalibrated_chunk_id=rc.recalibrated_chunk_id,
                source_id=rc.source_id,
                organization_id=rc.organization_id,
                document_title=rc.document_title,
                source_url=rc.source_url,
                original_block_ids=rc.original_block_ids,
                original_source_locations=rc.original_source_locations,
                heading_path=rc.heading_path,
                language=rc.language,
                medical_domains=rc.medical_domains,
                raw_file_sha256=rc.raw_file_sha256,
                extracted_document_sha256=rc.extracted_document_sha256,
                original_chunk_sha256=rc.original_chunk_sha256,
                recalibrated_chunk_sha256=rc.recalibrated_chunk_sha256,
                model_repository=cfg.model_repository,
                model_revision=cfg.model_revision,
                model_configuration_hash=model_info.model_configuration_hash,
                tokenizer_configuration_hash=model_info.tokenizer_configuration_hash,
                exact_token_count=rc.exact_total_token_count,
                token_count_method=rc.token_count_method,
                embedding_dimension=cfg.expected_dimension,
                embedding_dtype="float32",
                embedding_normalized=True,
                vector_row_index=row_idx,
                vector_sha256=vec_sha,
                license_status=rc.license_status,
                license_reference=rc.license_reference,
                attribution_requirements=rc.attribution_requirements,
                usage_restrictions=rc.usage_restrictions,
                refresh_requirements=rc.refresh_requirements,
                clinical_review_status=rc.clinical_review_status,
                ingestion_allowed=False,
                patient_facing_allowed=False,
                clinical_use_allowed=False,
            )
            vec_metas.append(vm)
            chunk_texts.append(rc.chunk_text)
            metas_by_doc.setdefault(rc.source_id, []).append(vm)

        quality_res = validate_embedding_matrix_and_metadata(
            matrix=matrix,
            metadata_rows=vec_metas,
            model_configuration_hash=model_info.model_configuration_hash,
            tokenizer_configuration_hash=model_info.tokenizer_configuration_hash,
            config=cfg,
            chunk_texts_by_row=chunk_texts,
        )
        if not quality_res.is_valid:
            raise EmbeddingPipelineError(
                "Generated embeddings failed numerical/governance validation: "
                + "; ".join(quality_res.failure_reasons)
            )

        storage_manifest = save_candidate_embeddings(
            matrix=matrix,
            metadata_rows=vec_metas,
            quality_result=quality_res,
            model_info=model_info,
            config=cfg,
        )

        # Save per-document embedding metadata packages
        for sid, doc_vms in metas_by_doc.items():
            emb_meta_path = resolve_embedding_metadata_path(
                sid, embedding_metadata_dir=cfg.embedding_metadata_dir
            )
            _atomic_write_json(
                emb_meta_path,
                {
                    "schema_version": EMBEDDING_SCHEMA_VERSION,
                    "source_id": sid,
                    "model_repository": cfg.model_repository,
                    "model_revision": cfg.model_revision,
                    "vector_count": len(doc_vms),
                    "vector_row_indices": [m.vector_row_index for m in doc_vms],
                    "embedding_ids": [m.embedding_id for m in doc_vms],
                    "clinical_review_status": doc_vms[0].clinical_review_status,
                    "ingestion_allowed": False,
                    "patient_facing_allowed": False,
                    "clinical_use_allowed": False,
                },
            )

        # Overall source coverage across permitted docs
        perm_orig_blocks = {
            (sid, bid)
            for sid in permitted_doc_ids
            for ch in orig_chunks_by_doc[sid]
            for bid in ch.original_block_ids
        }
        perm_cov_blocks = {
            (vm.source_id, bid)
            for vm in vec_metas
            for bid in vm.original_block_ids
        }
        overall_cov = (
            round(len(perm_cov_blocks & perm_orig_blocks) / len(perm_orig_blocks), 4)
            if perm_orig_blocks
            else 0.0
        )

        summary = EmbeddingSummary(
            documents_inspected=len(chunk_manifest.inventory),
            documents_permitted=docs_permitted,
            documents_blocked=docs_blocked,
            original_chunks_inspected=len(all_orig_chunks),
            chunks_permitted=len(permitted_recal_chunks),
            chunks_requiring_recalibration=total_req_recal,
            chunks_successfully_recalibrated=total_split_ok,
            chunks_requiring_technical_review=total_tech_review,
            final_calibrated_chunks=total_recal_chunks,
            successfully_embedded_chunks=matrix.shape[0],
            failed_embeddings=0,
            embedding_matrix_shape=(int(matrix.shape[0]), int(matrix.shape[1])),
            embedding_dimension=cfg.expected_dimension,
            embedding_dtype="float32",
            total_embedding_storage_bytes=storage_manifest.total_storage_bytes,
            overall_source_coverage_ratio=overall_cov,
            batch_size_used=cfg.batch_size,
            execution_device="cpu",
            pending_clinical_reviews=docs_permitted,
            approved_clinical_reviews=0,
            production_eligible_documents=0,
            production_eligible_chunks=0,
            production_eligible_embeddings=0,
            clinical_use_allowed=False,
            patient_facing_allowed=False,
        )

        pipeline_res = EmbeddingPipelineResult(
            schema_version=EMBEDDING_SCHEMA_VERSION,
            generated_at_utc=now_iso,
            model_repository=cfg.model_repository,
            model_revision=cfg.model_revision,
            summary=summary,
            quality_result=quality_res,
            storage_manifest=storage_manifest,
            calibration_manifest=cal_manifest,
            inventory=tuple(inventory_entries),
        )
        return pipeline_res, gen_stats


def run_embedding_smoke_evaluation(
    model_manager: EmbeddingModelManager,
    tokenizer: ExactModelTokenizer,
    *,
    report_path: Path | None = None,
) -> dict[str, Any]:
    """
    Execute offline synthetic smoke evaluation (English, medical, Tamil, Tanglish,
    Indian food terms, cross-language similarity, and repeat consistency).

    Reports actual measured cosine similarities without claiming clinical validation.
    """
    import torch

    pairs = (
        ("identical_english", "Eat whole grains and limit added sugars.", "Eat whole grains and limit added sugars."),
        ("related_english_medical", "High blood pressure increases risk of heart disease and stroke.", "Hypertension raises the risk of cardiovascular disease and stroke."),
        ("unrelated_english", "Check daily dietary fiber intake with vegetables and lentils.", "Update server software packages using virtual environment tools."),
        ("english_diabetes_nutrition", "Manage blood glucose with balanced carbohydrate portions and vegetables.", "Healthy eating with high-fiber foods supports diabetes management."),
        ("tamil_related", "சர்க்கரை நோய் உள்ளவர்கள் நார்ச்சத்து அதிகம் உள்ள உணவுகளை சாப்பிடலாம்.", "நீரிழிவு நோய்க்கு நார்ச்சத்து மற்றும் காய்கறிகள் உதவும்."),
        ("tamil_unrelated", "தினமும் போதுமான தண்ணீர் குடிக்க வேண்டும்.", "கணினி நிரலாக்கத்தில் தரவுத்தளம் முக்கியம்."),
        ("tanglish_related", "Sugar patient daily ragi idli, keerai sapidalam.", "Diabetes irukkavanga ragi idli and keerai saptal nalladhu."),
        ("tanglish_unrelated", "Ragi dosai and sambar breakfast healthy option.", "Cricket match inaikku night start aagum."),
        ("cross_language_english_tamil", "Eat vegetables and greens daily to control blood sugar.", "இரத்த சர்க்கரையை கட்டுப்படுத்த தினமும் காய்கறிகள் மற்றும் கீரை சாப்பிடுங்கள்."),
        ("cross_language_english_tanglish", "Reduce salt and fried foods for high blood pressure.", "BP control panna uppu matrum oil food kammi pannanum."),
        ("indian_food_terminology", "Ragi idli with drumstick leaves sambar is rich in calcium and iron.", "Finger millet steamed cake with moringa lentil stew provides calcium and iron."),
    )

    all_texts = [t for _, a, b in pairs for t in (a, b)]
    model = model_manager.load_model()
    with torch.no_grad():
        vecs = np.asarray(
            model.encode(
                all_texts,
                batch_size=8,
                show_progress_bar=False,
                normalize_embeddings=True,
                convert_to_numpy=True,
                device="cpu",
            ),
            dtype=np.float32,
        )

    results: list[dict[str, Any]] = []
    for idx, (category, text_a, text_b) in enumerate(pairs):
        va = vecs[2 * idx]
        vb = vecs[2 * idx + 1]
        cos_sim = round(float(np.dot(va, vb)), 6)
        tok_a = tokenizer.count_tokens(text_a)
        tok_b = tokenizer.count_tokens(text_b)
        results.append({
            "category": category,
            "text_a": text_a,
            "text_b": text_b,
            "cosine_similarity": cos_sim,
            "text_a_exact_tokens": tok_a.exact_total_token_count,
            "text_b_exact_tokens": tok_b.exact_total_token_count,
            "text_a_unk_tokens": tok_a.unk_token_count,
            "text_b_unk_tokens": tok_b.unk_token_count,
        })

    repeat_ok, max_repeat_diff = verify_repeated_inference_consistency(
        model_manager,
        [pairs[0][1], pairs[4][1], pairs[6][1]],
    )

    payload = {
        "schema_version": EMBEDDING_SCHEMA_VERSION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "evaluation_classification": "SYNTHETIC_SMOKE_EVALUATION_ONLY",
        "clinical_retrieval_validated": False,
        "tamil_clinically_validated": False,
        "tanglish_clinically_validated": False,
        "model_repository": model_manager.config.model_repository,
        "model_revision": model_manager.config.model_revision,
        "execution_device": "cpu",
        "repeated_inference_consistent": repeat_ok,
        "repeated_inference_max_abs_diff": max_repeat_diff,
        "pair_results": results,
    }
    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        _atomic_write_json(report_path, payload)
    return payload


def write_embedding_audit_reports(
    pipeline_result: EmbeddingPipelineResult,
    generation_stats: EmbeddingGenerationStats,
    *,
    reports_dir: Path,
) -> tuple[Path, Path]:
    """Write `embedding_quality_report.json` and `embedding_statistics.json` atomically."""
    reports_dir.mkdir(parents=True, exist_ok=True)
    quality_path = reports_dir / "embedding_quality_report.json"
    stats_path = reports_dir / "embedding_statistics.json"

    _atomic_write_json(
        quality_path,
        {
            "schema_version": pipeline_result.schema_version,
            "generated_at_utc": pipeline_result.generated_at_utc,
            "review_classification": "TECHNICAL_EMBEDDING_QUALITY_ONLY",
            "clinical_approval_granted": False,
            "model_repository": pipeline_result.model_repository,
            "model_revision": pipeline_result.model_revision,
            "quality_result": pipeline_result.quality_result.model_dump(mode="json"),
            "inventory": [row.model_dump(mode="json") for row in pipeline_result.inventory],
        },
    )

    _atomic_write_json(
        stats_path,
        {
            "schema_version": pipeline_result.schema_version,
            "generated_at_utc": pipeline_result.generated_at_utc,
            "summary": pipeline_result.summary.model_dump(mode="json"),
            "execution_telemetry": {
                "batch_size_used": generation_stats.batch_size,
                "batch_count": generation_stats.batch_count,
                "duration_seconds": generation_stats.duration_seconds,
                "cpu_processor": generation_stats.cpu_processor,
                "cpu_cores": generation_stats.cpu_cores,
                "peak_rss_mb": generation_stats.peak_rss_mb,
            },
            "calibration_summary": {
                "original_chunks_inspected": pipeline_result.calibration_manifest.original_chunks_inspected,
                "chunks_requiring_recalibration": pipeline_result.calibration_manifest.chunks_requiring_recalibration,
                "chunks_successfully_recalibrated": pipeline_result.calibration_manifest.chunks_successfully_recalibrated,
                "chunks_requiring_technical_review": pipeline_result.calibration_manifest.chunks_requiring_technical_review,
                "final_calibrated_chunks": pipeline_result.calibration_manifest.final_calibrated_chunks,
                "final_embeddable_chunks": pipeline_result.calibration_manifest.final_embeddable_chunks,
                "max_final_exact_token_count": pipeline_result.calibration_manifest.max_final_exact_token_count,
            },
        },
    )
    return quality_path, stats_path
