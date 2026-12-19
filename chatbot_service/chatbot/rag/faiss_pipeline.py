"""
NutriCare AI - STEP 12.9 Candidate FAISS Vector Indexing Pipeline.

Builds, validates, atomically stores inside `indexes/faiss/candidate_review/`,
and reports on the STEP 12.9 semantic vector index without modifying STEP 12.8
artifacts or enabling production retrieval.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from chatbot.rag.embedding_config import EmbeddingConfig
from chatbot.rag.faiss_config import FaissConfig
from chatbot.rag.faiss_index_builder import build_faiss_index_and_records
from chatbot.rag.faiss_index_storage import save_faiss_index
from chatbot.rag.faiss_schemas import FaissManifest, FaissValidationResult
from chatbot.rag.faiss_validator import validate_faiss_index
from chatbot.rag.organization_verifier import _atomic_write_json


class FaissPipelineError(RuntimeError):
    """Raised when STEP 12.9 FAISS indexing pipeline fails validation."""


class FaissIndexPipeline:
    """Offline, fail-closed pipeline constructing `candidate_faiss.index`."""

    def __init__(
        self,
        *,
        faiss_config: FaissConfig | None = None,
        embedding_config: EmbeddingConfig | None = None,
    ) -> None:
        self.faiss_config = faiss_config if faiss_config is not None else FaissConfig()
        self.embedding_config = embedding_config

    def run(
        self,
        *,
        reports_dir: Path | None = None,
        generated_at_utc: str | None = None,
    ) -> tuple[FaissManifest, FaissValidationResult]:
        cfg = self.faiss_config
        index, records, matrix, emb_manifest = build_faiss_index_and_records(
            embedding_config=self.embedding_config,
            faiss_config=cfg,
        )
        validation = validate_faiss_index(
            index=index,
            records=records,
            source_matrix=matrix,
            emb_manifest=emb_manifest,
            config=cfg,
        )
        if not validation.is_valid:
            raise FaissPipelineError(
                "FAISS index failed validation: " + "; ".join(validation.failure_reasons)
            )

        now_iso = generated_at_utc or datetime.now(timezone.utc).isoformat()
        manifest = save_faiss_index(
            index=index,
            records=records,
            emb_manifest=emb_manifest,
            config=cfg,
            generated_at_utc=now_iso,
        )

        if reports_dir is not None:
            reports_dir.mkdir(parents=True, exist_ok=True)
            _atomic_write_json(
                reports_dir / "faiss_index_report.json",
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
