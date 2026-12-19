"""
NutriCare AI - Local CPU Embedding Generator.

Generates normalized float32 dense embeddings exclusively from validated
recalibrated candidate chunks using the verified local SentenceTransformer model
on CPU in eval/no-grad mode, with strict pre-inference exact-token validation
and zero silent truncation or network transmission.
"""

from __future__ import annotations

import os
import platform
import time
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from chatbot.rag.embedding_config import EmbeddingConfig
from chatbot.rag.embedding_model_manager import EmbeddingModelManager
from chatbot.rag.embedding_schemas import RecalibratedMedicalChunk
from chatbot.rag.exact_tokenizer import ExactModelTokenizer


class EmbeddingGenerationError(RuntimeError):
    """Raised when embedding generation fails preflight checks or CPU inference."""


@dataclass(frozen=True, slots=True)
class EmbeddingGenerationStats:
    """Measured runtime execution telemetry for batch embedding generation."""

    input_chunk_count: int
    embedded_chunk_count: int
    blocked_chunk_count: int
    failed_chunk_count: int
    batch_count: int
    batch_size: int
    embedding_dimension: int
    embedding_dtype: str
    duration_seconds: float
    cpu_processor: str
    cpu_cores: int
    peak_rss_mb: float | None


def _current_process_peak_rss_mb() -> float | None:
    """Measure process peak working set size conservatively on Windows via kernel32/psapi."""
    try:
        import ctypes
        from ctypes import wintypes

        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        pmc = PROCESS_MEMORY_COUNTERS()
        pmc.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
        get_proc = ctypes.windll.kernel32.GetCurrentProcess
        get_proc.restype = wintypes.HANDLE
        get_mem = ctypes.windll.psapi.GetProcessMemoryInfo
        get_mem.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESS_MEMORY_COUNTERS), wintypes.DWORD]
        get_mem.restype = wintypes.BOOL
        handle = get_proc()
        ok = get_mem(handle, ctypes.byref(pmc), pmc.cb)
        if ok:
            return round(pmc.PeakWorkingSetSize / (1024.0 * 1024.0), 2)
    except Exception:
        pass
    return None


def generate_candidate_embeddings(
    chunks: Sequence[RecalibratedMedicalChunk],
    *,
    model_manager: EmbeddingModelManager,
    tokenizer: ExactModelTokenizer,
    config: EmbeddingConfig | None = None,
    blocked_chunk_count: int = 0,
) -> tuple[np.ndarray, EmbeddingGenerationStats]:
    """
    Generate float32 L2-normalized CPU embeddings for validated chunks.

    Enforces exact sequence length before calling `model.encode(...)` so zero
    inputs are silently truncated.
    """
    cfg = config if config is not None else model_manager.config
    chunk_list = list(chunks)

    if len(chunk_list) > cfg.max_input_chunks:
        raise EmbeddingGenerationError(
            f"Input chunk count ({len(chunk_list)}) exceeds max_input_chunks ({cfg.max_input_chunks}); silent truncation prohibited."
        )

    if not chunk_list:
        empty = np.zeros((0, cfg.expected_dimension), dtype=np.float32)
        stats = EmbeddingGenerationStats(
            input_chunk_count=0,
            embedded_chunk_count=0,
            blocked_chunk_count=blocked_chunk_count,
            failed_chunk_count=0,
            batch_count=0,
            batch_size=cfg.batch_size,
            embedding_dimension=cfg.expected_dimension,
            embedding_dtype="float32",
            duration_seconds=0.0,
            cpu_processor=platform.processor() or platform.machine(),
            cpu_cores=os.cpu_count() or 1,
            peak_rss_mb=_current_process_peak_rss_mb(),
        )
        return empty, stats

    texts: list[str] = []
    for ch in chunk_list:
        if not ch.chunk_text.strip():
            raise EmbeddingGenerationError(f"Empty chunk text refused: {ch.recalibrated_chunk_id}")
        if ch.quality_status != "PASS":
            raise EmbeddingGenerationError(
                f"Non-PASS chunk refused before inference: {ch.recalibrated_chunk_id} ({ch.quality_status})"
            )
        if ch.ingestion_allowed is not False or ch.patient_facing_allowed is not False or ch.clinical_use_allowed is not False:
            raise EmbeddingGenerationError(f"Unsafe governance flag on chunk: {ch.recalibrated_chunk_id}")

        tok_res = tokenizer.count_tokens(
            ch.chunk_text,
            chunk_id=ch.recalibrated_chunk_id,
            source_id=ch.source_id,
        )
        if tok_res.exceeds_effective_limit:
            raise EmbeddingGenerationError(
                f"Chunk {ch.recalibrated_chunk_id} ({tok_res.exact_total_token_count} exact tokens) exceeds model sequence limit "
                f"({tokenizer.effective_max_seq_length}); silent truncation prohibited."
            )
        texts.append(ch.chunk_text)

    model = model_manager.load_model()
    import torch

    batch_size = cfg.batch_size
    batches = (len(texts) + batch_size - 1) // batch_size
    start = time.perf_counter()

    try:
        with torch.no_grad():
            matrix = model.encode(
                texts,
                batch_size=batch_size,
                show_progress_bar=False,
                normalize_embeddings=cfg.normalize_embeddings,
                convert_to_numpy=True,
                device="cpu",
            )
    except Exception as error:
        raise EmbeddingGenerationError(f"Local CPU embedding generation failed: {error}") from None

    elapsed = round(time.perf_counter() - start, 4)
    arr = np.asarray(matrix, dtype=np.float32)

    if arr.ndim != 2 or arr.shape != (len(texts), cfg.expected_dimension):
        raise EmbeddingGenerationError(
            f"Unexpected embedding matrix shape {arr.shape}, expected {(len(texts), cfg.expected_dimension)}."
        )

    stats = EmbeddingGenerationStats(
        input_chunk_count=len(texts),
        embedded_chunk_count=arr.shape[0],
        blocked_chunk_count=blocked_chunk_count,
        failed_chunk_count=0,
        batch_count=batches,
        batch_size=batch_size,
        embedding_dimension=arr.shape[1],
        embedding_dtype=str(arr.dtype),
        duration_seconds=elapsed,
        cpu_processor=platform.processor() or platform.machine(),
        cpu_cores=os.cpu_count() or 1,
        peak_rss_mb=_current_process_peak_rss_mb(),
    )
    return arr, stats
