"""
NutriCare AI - STEP 12.11 Fail-Closed Metadata, License, Freshness & Eligibility Filter.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from chatbot.rag.chunk_metadata import assess_source_freshness
from chatbot.rag.chunking_schemas import FreshnessStatus
from chatbot.rag.hybrid_schemas import HybridMetadataFilter
from chatbot.rag.source_schemas import PERMITTED_LICENSE_STATUSES
from chatbot.rag.source_registry import MedicalSourceRegistry


def evaluate_record_retrieval_gate(
    *,
    source_id: str,
    organization_id: str,
    language: str,
    medical_domains: tuple[str, ...],
    license_status: str,
    license_reference: str | None,
    refresh_requirements: str | None,
    clinical_review_status: str,
    downloaded_at_by_source: dict[str, str],
    registry: MedicalSourceRegistry,
    elig_by_source: dict[str, object],
    mode: Literal["candidate_research", "production"],
    reference_utc: datetime,
    metadata_filter: HybridMetadataFilter | None = None,
    nhs_refresh_days: int = 7,
) -> tuple[bool, FreshnessStatus, bool, str | None]:
    """Enforce fail-closed metadata, license, freshness, and production clinical gates."""
    if not source_id or not organization_id or not license_reference:
        return False, "NOT_SPECIFIED", False, "missing_mandatory_governance_metadata"
    if license_status not in PERMITTED_LICENSE_STATUSES:
        return False, "NOT_SPECIFIED", False, f"disallowed_license_{license_status}"

    if metadata_filter is not None:
        if metadata_filter.medical_domains and not (set(medical_domains) & set(metadata_filter.medical_domains)):
            return False, "NOT_SPECIFIED", False, "filtered_domain"
        if metadata_filter.organization_ids and organization_id not in metadata_filter.organization_ids:
            return False, "NOT_SPECIFIED", False, "filtered_organization"
        if metadata_filter.languages and language not in metadata_filter.languages:
            return False, "NOT_SPECIFIED", False, "filtered_language"
        if metadata_filter.exclude_source_ids and source_id in metadata_filter.exclude_source_ids:
            return False, "NOT_SPECIFIED", False, "filtered_excluded_source"

    try:
        doc = registry.get_document(source_id)
        org = registry.get_organization(organization_id)
        elig = elig_by_source.get(source_id) or registry.get_document_eligibility(
            source_id, reference_date=reference_utc.date()
        )
    except Exception:
        return False, "NOT_SPECIFIED", False, "missing_registry_record"

    if org.organization_status != "ACTIVE" or org.verification_status != "VERIFIED":
        return False, "NOT_SPECIFIED", False, "organization_not_verified"
    if doc.document_status in ("REJECTED", "WITHDRAWN", "SUPERSEDED", "EXPIRED"):
        return False, "NOT_SPECIFIED", False, f"document_status_{doc.document_status.lower()}"
    if doc.clinical_review_status == "REJECTED" or clinical_review_status == "REJECTED":
        return False, "NOT_SPECIFIED", False, "clinically_rejected"

    fresh_status: FreshnessStatus = "FRESH"
    if refresh_requirements:
        fresh_status, reason = assess_source_freshness(
            refresh_requirements=refresh_requirements,
            downloaded_at_utc=downloaded_at_by_source.get(source_id),
            reference_utc=reference_utc,
            default_nhs_days=nhs_refresh_days,
        )
        if fresh_status == "STALE":
            return False, fresh_status, bool(getattr(elig, "eligible", False)), reason or "stale_source"

    prod_elig = bool(getattr(elig, "eligible", False))
    if mode == "production" and not prod_elig:
        return False, fresh_status, False, "not_clinically_approved_for_production"

    return True, fresh_status, prod_elig, None
