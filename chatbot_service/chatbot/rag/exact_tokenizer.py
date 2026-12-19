"""
NutriCare AI - Exact Embedding Model Tokenizer & Corpus Calibration.

Uses the verified local Hugging Face model tokenizer (`local_files_only=True`,
`truncation=False`, `add_special_tokens=True`) to measure exact input lengths
against Sentence Transformers' verified effective `max_seq_length`, inspect
special token overhead and `<unk>` occurrences across English, Tamil, and
Tanglish text, and generate `tokenizer_calibration_report.json` BEFORE any
corpus embedding generation.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from chatbot.rag.chunking_schemas import MedicalTextChunk
from chatbot.rag.embedding_config import (
    EXACT_TOKENIZER_METHOD,
    EmbeddingConfig,
)
from chatbot.rag.embedding_model_manager import EmbeddingModelManager
from chatbot.rag.embedding_schemas import (
    ChunkCalibrationComparisonEntry,
    ExactTokenizationResult,
    TokenizerCalibrationReport,
)
from chatbot.rag.organization_verifier import _atomic_write_json
from chatbot.rag.token_estimator import format_heading_context_prefix


class ExactTokenizerError(ValueError):
    """Raised when invalid input or truncation misconfiguration occurs."""


def _detect_script(text: str) -> str:
    stripped = text.strip()
    if not stripped:
        return "none"
    non_ascii = sum(1 for ch in stripped if ord(ch) > 127)
    has_tamil = any("\u0b80" <= ch <= "\u0bff" for ch in stripped)
    has_ascii = any(("a" <= ch <= "z") or ("A" <= ch <= "Z") for ch in stripped)
    if has_tamil and has_ascii:
        return "mixed_tamil_latin"
    if has_tamil:
        return "tamil"
    if non_ascii > 0:
        return "mixed_unicode_latin"
    return "latin_ascii"


def _percentile(sorted_vals: list[int], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    pos = (len(sorted_vals) - 1) * (pct / 100.0)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return round(float(sorted_vals[lo]), 2)
    frac = pos - lo
    return round(sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac, 2)


class ExactModelTokenizer:
    """
    Wrapper around the verified local Hugging Face tokenizer with truncation
    strictly disabled during exact length measurement.
    """

    def __init__(
        self,
        *,
        tokenizer: Any | None = None,
        model_manager: EmbeddingModelManager | None = None,
        config: EmbeddingConfig | None = None,
        effective_max_seq_length: int | None = None,
        transformer_max_position_embeddings: int | None = None,
    ) -> None:
        self.config = config if config is not None else EmbeddingConfig()
        self._manager = model_manager
        self._tokenizer = tokenizer

        if self._tokenizer is None:
            mgr = self._manager if self._manager is not None else EmbeddingModelManager(self.config)
            self._manager = mgr
            info = mgr.get_model_info()
            self._tokenizer = mgr.load_tokenizer()
            self.effective_max_seq_length = (
                effective_max_seq_length
                if effective_max_seq_length is not None
                else info.sentence_transformer_max_seq_length
            )
            self.transformer_max_position_embeddings = (
                transformer_max_position_embeddings
                if transformer_max_position_embeddings is not None
                else info.transformer_max_position_embeddings
            )
            self.model_limitations = info.known_limitations
        else:
            self.effective_max_seq_length = (
                effective_max_seq_length
                if effective_max_seq_length is not None
                else self.config.model_max_seq_length
            )
            self.transformer_max_position_embeddings = (
                transformer_max_position_embeddings
                if transformer_max_position_embeddings is not None
                else self.config.transformer_max_position_embeddings
            )
            self.model_limitations = (
                "Injected tokenizer mode for offline unit testing.",
            )

        num_spec_fn = getattr(self._tokenizer, "num_special_tokens_to_add", None)
        if callable(num_spec_fn):
            try:
                overhead = int(num_spec_fn(pair=False))
            except TypeError:
                overhead = int(num_spec_fn())
        else:
            probe_full = self._tokenizer("sample", add_special_tokens=True, truncation=False)["input_ids"]
            probe_bare = self._tokenizer("sample", add_special_tokens=False, truncation=False)["input_ids"]
            overhead = len(probe_full) - len(probe_bare)
        self.special_token_overhead = overhead if overhead >= 2 else self.config.special_token_overhead

    @property
    def effective_content_token_limit(self) -> int:
        return self.effective_max_seq_length - self.special_token_overhead

    def count_tokens(
        self,
        text: str,
        *,
        chunk_id: str | None = None,
        source_id: str | None = None,
    ) -> ExactTokenizationResult:
        """Measure exact content + special token counts with truncation disabled."""
        if not isinstance(text, str):
            raise ExactTokenizerError("Input text must be a string for exact tokenization.")

        stripped = text.strip()
        if not stripped:
            return ExactTokenizationResult(
                chunk_id=chunk_id,
                source_id=source_id,
                text_char_count=0,
                word_count=0,
                exact_content_token_count=0,
                special_token_count=0,
                exact_total_token_count=0,
                effective_max_seq_length=self.effective_max_seq_length,
                transformer_max_position_embeddings=self.transformer_max_position_embeddings,
                exceeds_effective_limit=False,
                tokens_over_limit=0,
                unicode_script_detected="none",
                unk_token_count=0,
                token_count_method=EXACT_TOKENIZER_METHOD,
                model_repository=self.config.model_repository,
                model_revision=self.config.model_revision,
                truncation_applied=False,
            )

        encoded_full = self._tokenizer(
            stripped,
            add_special_tokens=True,
            truncation=False,
            return_attention_mask=False,
            return_token_type_ids=False,
        )
        encoded_content = self._tokenizer(
            stripped,
            add_special_tokens=False,
            truncation=False,
            return_attention_mask=False,
            return_token_type_ids=False,
        )
        full_ids: list[int] = list(encoded_full["input_ids"])
        content_ids: list[int] = list(encoded_content["input_ids"])

        total_count = len(full_ids)
        content_count = len(content_ids)
        special_count = max(0, total_count - content_count)
        if total_count != content_count + special_count:
            content_count = max(0, total_count - special_count)

        unk_id = getattr(self._tokenizer, "unk_token_id", None)
        unk_count = (
            sum(1 for tid in content_ids if tid == unk_id)
            if unk_id is not None
            else 0
        )

        exceeds = total_count > self.effective_max_seq_length
        over = max(0, total_count - self.effective_max_seq_length)

        return ExactTokenizationResult(
            chunk_id=chunk_id,
            source_id=source_id,
            text_char_count=len(stripped),
            word_count=len(stripped.split()),
            exact_content_token_count=content_count,
            special_token_count=special_count,
            exact_total_token_count=total_count,
            effective_max_seq_length=self.effective_max_seq_length,
            transformer_max_position_embeddings=self.transformer_max_position_embeddings,
            exceeds_effective_limit=exceeds,
            tokens_over_limit=over,
            unicode_script_detected=_detect_script(stripped),
            unk_token_count=unk_count,
            token_count_method=EXACT_TOKENIZER_METHOD,
            model_repository=self.config.model_repository,
            model_revision=self.config.model_revision,
            truncation_applied=False,
        )

    def count_chunk_parts(
        self,
        heading_path: tuple[str, ...],
        body_text: str,
        *,
        chunk_id: str | None = None,
        source_id: str | None = None,
    ) -> ExactTokenizationResult:
        """Measure `[heading_path]\\n<body>` using exact same formatting sent to model."""
        prefix = format_heading_context_prefix(heading_path)
        full = f"{prefix}\n{body_text.strip()}".strip() if prefix else body_text.strip()
        return self.count_tokens(full, chunk_id=chunk_id, source_id=source_id)


def calibrate_candidate_chunks(
    chunks: Sequence[MedicalTextChunk],
    tokenizer: ExactModelTokenizer,
    *,
    report_path: Path | None = None,
) -> TokenizerCalibrationReport:
    """
    Measure exact token counts on all candidate chunks (truncation disabled) and
    optionally persist `reports/rag_audit/tokenizer_calibration_report.json`.
    """
    measurements: list[ChunkCalibrationComparisonEntry] = []
    est_vals: list[int] = []
    exact_vals: list[int] = []
    deltas: list[int] = []

    for ch in chunks:
        res = tokenizer.count_tokens(
            ch.chunk_text,
            chunk_id=ch.chunk_id,
            source_id=ch.source_id,
        )
        delta = res.exact_total_token_count - ch.estimated_token_count
        measurements.append(
            ChunkCalibrationComparisonEntry(
                chunk_id=ch.chunk_id,
                source_id=ch.source_id,
                original_estimated_tokens=ch.estimated_token_count,
                exact_total_token_count=res.exact_total_token_count,
                token_delta=delta,
                effective_model_limit=tokenizer.effective_max_seq_length,
                requires_recalibration=res.exceeds_effective_limit,
            )
        )
        est_vals.append(ch.estimated_token_count)
        exact_vals.append(res.exact_total_token_count)
        deltas.append(delta)

    sorted_exact = sorted(exact_vals)
    exceeding = sum(1 for m in measurements if m.requires_recalibration)
    within = len(measurements) - exceeding

    delta_dist = {
        "provisional_underestimated_exact_gt_est": sum(1 for d in deltas if d > 0),
        "exact_match": sum(1 for d in deltas if d == 0),
        "provisional_overestimated_exact_lt_est": sum(1 for d in deltas if d < 0),
    }

    report = TokenizerCalibrationReport(
        schema_version=tokenizer.config.schema_version,
        generated_at_utc=datetime.now(timezone.utc).isoformat(),
        model_repository=tokenizer.config.model_repository,
        model_revision=tokenizer.config.model_revision,
        effective_model_seq_length=tokenizer.effective_max_seq_length,
        special_token_overhead=tokenizer.special_token_overhead,
        effective_content_token_limit=tokenizer.effective_content_token_limit,
        original_chunk_count=len(measurements),
        original_estimated_min=min(est_vals) if est_vals else 0,
        original_estimated_avg=round(sum(est_vals) / len(est_vals), 2) if est_vals else 0.0,
        original_estimated_max=max(est_vals) if est_vals else 0,
        exact_token_min=min(exact_vals) if exact_vals else 0,
        exact_token_avg=round(sum(exact_vals) / len(exact_vals), 2) if exact_vals else 0.0,
        exact_token_max=max(exact_vals) if exact_vals else 0,
        exact_token_percentiles={
            "p10": _percentile(sorted_exact, 10),
            "p25": _percentile(sorted_exact, 25),
            "p50": _percentile(sorted_exact, 50),
            "p75": _percentile(sorted_exact, 75),
            "p90": _percentile(sorted_exact, 90),
            "p95": _percentile(sorted_exact, 95),
            "p99": _percentile(sorted_exact, 99),
        },
        chunks_within_limit=within,
        chunks_exceeding_limit=exceeding,
        delta_min=min(deltas) if deltas else 0,
        delta_avg=round(sum(deltas) / len(deltas), 2) if deltas else 0.0,
        delta_max=max(deltas) if deltas else 0,
        delta_distribution=delta_dist,
        model_limitations=tokenizer.model_limitations,
        chunk_measurements=tuple(measurements),
    )

    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        _atomic_write_json(report_path, report.model_dump(mode="json"))

    return report
