"""
NutriCare AI - Embedding Input Validator.

Fail-closed governance & integrity validator authorizing recalibrated candidate
chunks before local CPU inference. Distinctly verifies:
1. Parent source identity and active verified organization.
2. Document-specific indexing_embedding_permitted, rag_processing_permitted,
   local_storage_permitted, license status, and attribution inheritance.
3. Offline license refresh freshness (e.g., NHS 7-day OGL window).
4. Upstream raw, extracted, original chunk, and recalibrated chunk SHA256 hashes.
5. Non-empty chunk text, quality_status == PASS, fresh exact tokenizer re-check
   (no silent truncation), pinned model/revision, and clinical/ingestion locks.
"""

from __future__ import annotations

import hashlib
import hmac
from collections.abc import Sequence
from datetime import datetime

from chatbot.rag.chunk_metadata import assess_source_freshness
from chatbot.rag.chunking_schemas import FreshnessStatus, MedicalTextChunk
from chatbot.rag.collection_schemas import CandidateMedicalDocument
from chatbot.rag.embedding_config import EmbeddingConfig
from chatbot.rag.embedding_schemas import (
    EmbeddingInputValidationResult,
    RecalibratedMedicalChunk,
)
from chatbot.rag.exact_tokenizer import ExactModelTokenizer
from chatbot.rag.source_schemas import (
    MedicalDocumentMetadata,
    MedicalSourceOrganization,
    MedicalSourcePolicy,
)


def validate_embedding_inputs_for_document(
    *,
    source_id: str,
    recalibrated_chunks: Sequence[RecalibratedMedicalChunk],
    original_chunks_by_id: dict[str, MedicalTextChunk],
    registry_doc: MedicalDocumentMetadata | None,
    organization: MedicalSourceOrganization | None,
    policy: MedicalSourcePolicy,
    candidate_meta: CandidateMedicalDocument | None,
    downloaded_at_utc: str | None,
    raw_file_sha256_actual: str | None,
    extracted_doc_sha256_actual: str | None,
    tokenizer: ExactModelTokenizer,
    config: EmbeddingConfig | None = None,
    reference_utc: datetime | None = None,
) -> tuple[tuple[RecalibratedMedicalChunk, ...], tuple[tuple[str, str], ...], EmbeddingInputValidationResult]:
    """
    Validate parent governance + every recalibrated candidate chunk for one document.

    Returns:
        `(permitted_chunks, excluded_chunk_reasons, validation_summary)`
    """
    cfg = config if config is not None else tokenizer.config
    doc_block_reasons: list[str] = []

    if registry_doc is None or registry_doc.source_id != source_id:
        doc_block_reasons.append(f"Unknown or unregistered source document '{source_id}'.")

    org_ok = (
        organization is not None
        and organization.organization_status == "ACTIVE"
        and organization.verification_status == "VERIFIED"
        and organization.verification_date is not None
    )
    if not org_ok:
        doc_block_reasons.append(f"Publisher organization for '{source_id}' is not ACTIVE and VERIFIED.")

    if registry_doc is not None and registry_doc.document_status in ("REJECTED", "WITHDRAWN", "SUPERSEDED", "EXPIRED"):
        doc_block_reasons.append(f"Source status '{registry_doc.document_status}' is blocked.")
    if registry_doc is not None and registry_doc.clinical_review_status == "REJECTED":
        doc_block_reasons.append("Clinically rejected source document is blocked.")

    freshness_status: FreshnessStatus = "NOT_SPECIFIED"
    emb_perm_ok = False
    lic_ok = False
    if registry_doc is not None:
        if candidate_meta is not None:
            lic_status = candidate_meta.license_evidence.license_status
            lic_ref = candidate_meta.license_evidence.license_reference
            perm = candidate_meta.usage_permission
            emb_perm_ok = bool(
                perm.local_storage_permitted
                and perm.text_extraction_permitted
                and perm.indexing_embedding_permitted
                and perm.rag_processing_permitted
                and perm.download_permission_status == "VERIFIED_ALLOWED"
                and perm.rag_permission_status == "VERIFIED_ALLOWED"
            )
            attr_ok = (not perm.attribution_required) or bool(perm.attribution_text and perm.attribution_text.strip())
            chunk_refresh = recalibrated_chunks[0].refresh_requirements if recalibrated_chunks else None
            refresh_req = "; ".join(
                dict.fromkeys(
                    s
                    for s in (
                        chunk_refresh,
                        *candidate_meta.license_evidence.restrictions,
                        *perm.restrictions,
                    )
                    if s and s.strip()
                )
            ) or None
        else:
            lic_status = registry_doc.license_status
            lic_ref = registry_doc.license_reference
            emb_perm_ok = bool(registry_doc.usage_permission_verified)
            attr_ok = True
            refresh_req = recalibrated_chunks[0].refresh_requirements if recalibrated_chunks else None

        lic_ok = lic_status in policy.allowed_license_statuses and bool(lic_ref)
        if not lic_ok:
            doc_block_reasons.append(f"License '{lic_status}' or license_reference missing/disallowed.")
        if not emb_perm_ok:
            doc_block_reasons.append("Explicit indexing_embedding_permitted / RAG permission is not verified.")
        if not attr_ok:
            doc_block_reasons.append("Mandatory source attribution text is missing.")

        freshness_status, stale_reason = assess_source_freshness(
            refresh_requirements=refresh_req,
            downloaded_at_utc=downloaded_at_utc,
            reference_utc=reference_utc,
            default_nhs_days=cfg.nhs_refresh_max_age_days,
        )
        if freshness_status == "STALE" and stale_reason:
            doc_block_reasons.append(stale_reason)

    hashes_ok = True
    if raw_file_sha256_actual is None or extracted_doc_sha256_actual is None:
        hashes_ok = False
        doc_block_reasons.append("Missing verified raw or extracted SHA256 digest on disk.")
    elif recalibrated_chunks:
        sample = recalibrated_chunks[0]
        if (
            not hmac.compare_digest(raw_file_sha256_actual, sample.raw_file_sha256)
            or not hmac.compare_digest(extracted_doc_sha256_actual, sample.extracted_document_sha256)
        ):
            hashes_ok = False
            doc_block_reasons.append("Upstream raw or extracted SHA256 mismatch on recalibrated chunk.")

    checks: list[tuple[str, bool]] = [
        ("parent_source_registered", registry_doc is not None),
        ("organization_verified_active", org_ok),
        ("license_and_embedding_permission_verified", lic_ok and emb_perm_ok),
        ("source_freshness_valid", freshness_status != "STALE"),
        ("upstream_hash_integrity", hashes_ok),
        ("nonempty_recalibrated_chunks", len(recalibrated_chunks) > 0),
    ]

    if doc_block_reasons or not recalibrated_chunks:
        excluded = tuple(
            (rc.recalibrated_chunk_id, "; ".join(doc_block_reasons) or "No recalibrated chunks present.")
            for rc in recalibrated_chunks
        )
        return (
            (),
            excluded,
            EmbeddingInputValidationResult(
                source_id=source_id,
                is_permitted=False,
                freshness_status=freshness_status,
                checks=tuple(checks),
                permitted_chunk_count=0,
                excluded_chunk_count=len(recalibrated_chunks),
                excluded_reasons=tuple(dict.fromkeys(doc_block_reasons or ["No recalibrated chunks."])),
                clinical_approval_granted=False,
                ingestion_allowed=False,
                patient_facing_allowed=False,
            ),
        )

    permitted: list[RecalibratedMedicalChunk] = []
    excluded_chunks: list[tuple[str, str]] = []
    all_chunk_checks_ok = True

    for rc in recalibrated_chunks:
        reasons: list[str] = []
        if rc.source_id != source_id:
            reasons.append("Mismatched source_id.")
        if rc.quality_status != "PASS":
            reasons.append(f"Chunk quality_status is '{rc.quality_status}', expected 'PASS'.")
        if not rc.chunk_text.strip():
            reasons.append("Chunk text is empty.")
        if rc.model_repository != cfg.model_repository or rc.model_revision != cfg.model_revision:
            reasons.append("Model repository or pinned revision mismatch.")
        if (
            rc.clinical_review_status == "REJECTED"
            or rc.ingestion_allowed is not False
            or rc.patient_facing_allowed is not False
            or rc.clinical_use_allowed is not False
        ):
            reasons.append("Unauthorized approval/ingestion flag or rejected review status.")

        actual_rc_sha = hashlib.sha256(rc.chunk_text.encode("utf-8")).hexdigest()
        if not hmac.compare_digest(actual_rc_sha, rc.recalibrated_chunk_sha256):
            reasons.append("recalibrated_chunk_sha256 mismatch.")

        orig = original_chunks_by_id.get(rc.parent_chunk_id)
        if orig is None or not hmac.compare_digest(orig.chunk_sha256, rc.original_chunk_sha256):
            reasons.append("Missing or hash-mismatched parent STEP 12.7 chunk.")

        # Never trust precomputed token count alone: re-verify using ExactModelTokenizer
        exact = tokenizer.count_tokens(
            rc.chunk_text,
            chunk_id=rc.recalibrated_chunk_id,
            source_id=rc.source_id,
        )
        if exact.exact_total_token_count != rc.exact_total_token_count:
            reasons.append(
                f"Stored exact_total_token_count ({rc.exact_total_token_count}) != tokenizer count ({exact.exact_total_token_count})."
            )
        if exact.exceeds_effective_limit:
            reasons.append(
                f"Exact token count ({exact.exact_total_token_count}) exceeds effective limit ({tokenizer.effective_max_seq_length})."
            )

        if reasons:
            all_chunk_checks_ok = False
            excluded_chunks.append((rc.recalibrated_chunk_id, "; ".join(reasons)))
        else:
            permitted.append(rc)

    checks.append(("all_permitted_chunks_exact_token_and_hash_valid", all_chunk_checks_ok or len(permitted) > 0))
    doc_is_permitted = len(permitted) > 0

    return (
        tuple(permitted),
        tuple(excluded_chunks),
        EmbeddingInputValidationResult(
            source_id=source_id,
            is_permitted=doc_is_permitted,
            freshness_status=freshness_status,
            checks=tuple(checks),
            permitted_chunk_count=len(permitted),
            excluded_chunk_count=len(excluded_chunks),
            excluded_reasons=tuple(dict.fromkeys(r for _, r in excluded_chunks)),
            clinical_approval_granted=False,
            ingestion_allowed=False,
            patient_facing_allowed=False,
        ),
    )
