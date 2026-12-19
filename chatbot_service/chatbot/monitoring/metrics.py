"""
NutriCare AI - STEP 28 Thread-Safe Sanitized Telemetry Registry.
"""

from __future__ import annotations

import threading
import time
from collections import Counter


class MetricsRegistry:
    """In-memory anonymized counter & latency collector (zero raw prompts or tokens logged)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._started_monotonic = time.monotonic()
        self._requests_by_path: Counter[str] = Counter()
        self._status_counts: Counter[int] = Counter()
        self._latency_sum_ms: float = 0.0
        self._latency_count: int = 0

    def record_http_request(self, *, path: str, status_code: int, latency_ms: float) -> None:
        clean_path = path.split("?")[0]
        with self._lock:
            self._requests_by_path[clean_path] += 1
            self._status_counts[int(status_code)] += 1
            self._latency_sum_ms += max(0.0, float(latency_ms))
            self._latency_count += 1

    def snapshot(self) -> dict:
        with self._lock:
            avg_ms = (self._latency_sum_ms / self._latency_count) if self._latency_count else 0.0
            return {
                "uptime_seconds": round(time.monotonic() - self._started_monotonic, 2),
                "total_requests": self._latency_count,
                "mean_latency_ms": round(avg_ms, 3),
                "requests_by_path": dict(self._requests_by_path),
                "status_counts": {str(k): v for k, v in sorted(self._status_counts.items())},
                "clinical_use_allowed": False,
                "patient_facing_rag_allowed": False,
            }


_global_metrics = MetricsRegistry()


def get_metrics_registry() -> MetricsRegistry:
    return _global_metrics
