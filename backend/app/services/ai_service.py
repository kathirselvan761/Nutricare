import asyncio
import time
from typing import Any, Optional

import httpx

from app.config import (
    AI_CONNECT_TIMEOUT_SECONDS,
    AI_READ_TIMEOUT_SECONDS,
    AI_STATUS_CACHE_TTL_SECONDS,
    ML_MODEL_BASE_URL,
)

_cache: dict[str, tuple[float, dict[str, Any]]] = {}


def clear_ai_status_cache() -> None:
    """Clear the in-memory AI status TTL cache."""
    _cache.clear()


def _get_cached(key: str) -> Optional[dict[str, Any]]:
    entry = _cache.get(key)
    if entry is None:
        return None
    cached_at, payload = entry
    if (time.monotonic() - cached_at) > AI_STATUS_CACHE_TTL_SECONDS:
        _cache.pop(key, None)
        return None
    return payload


def _set_cached(key: str, payload: dict[str, Any]) -> None:
    if AI_STATUS_CACHE_TTL_SECONDS > 0:
        _cache[key] = (time.monotonic(), payload)


def _build_timeout() -> httpx.Timeout:
    return httpx.Timeout(
        connect=AI_CONNECT_TIMEOUT_SECONDS,
        read=AI_READ_TIMEOUT_SECONDS,
        write=10.0,
        pool=10.0,
    )


def _unavailable_payload(error: str, http_status: Optional[int] = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "available": False,
        "status": "unavailable",
        "error": error,
    }
    if http_status is not None:
        payload["http_status"] = http_status
    return payload


async def _fetch_ml_json(
    path: str,
    client: Optional[httpx.AsyncClient] = None,
) -> dict[str, Any]:
    url = f"{ML_MODEL_BASE_URL}{path}"
    owns_client = client is None
    active_client = client or httpx.AsyncClient(timeout=_build_timeout())

    try:
        response = await active_client.get(url)
        if response.status_code >= 400:
            return _unavailable_payload(
                error=f"ML server returned HTTP {response.status_code}",
                http_status=response.status_code,
            )

        try:
            data = response.json()
        except ValueError:
            return _unavailable_payload("Invalid JSON response from ML server")

        if not isinstance(data, dict):
            return _unavailable_payload("Unexpected response format from ML server")

        return {**data, "available": True}
    except httpx.TimeoutException:
        return _unavailable_payload("ML server request timed out")
    except httpx.RequestError:
        return _unavailable_payload("Unable to reach ML server")
    finally:
        if owns_client:
            await active_client.aclose()


async def fetch_ai_health(use_cache: bool = True) -> dict[str, Any]:
    if use_cache:
        cached = _get_cached("health")
        if cached is not None:
            return cached
    result = await _fetch_ml_json("/health")
    if use_cache:
        _set_cached("health", result)
    return result


async def fetch_ai_models(use_cache: bool = True) -> dict[str, Any]:
    if use_cache:
        cached = _get_cached("models")
        if cached is not None:
            return cached
    result = await _fetch_ml_json("/models")
    if use_cache:
        _set_cached("models", result)
    return result


async def fetch_ai_safety(use_cache: bool = True) -> dict[str, Any]:
    if use_cache:
        cached = _get_cached("safety")
        if cached is not None:
            return cached
    result = await _fetch_ml_json("/safety")
    if use_cache:
        _set_cached("safety", result)
    return result


def _compute_overall_status(
    health_data: dict[str, Any],
    models_data: dict[str, Any],
    safety_data: dict[str, Any],
) -> str:
    health_ok = bool(health_data.get("available"))
    models_ok = bool(models_data.get("available"))
    safety_ok = bool(safety_data.get("available"))

    if not health_ok and not models_ok and not safety_ok:
        return "unavailable"
    if not health_ok:
        return "unavailable"

    models_map = models_data.get("models") if isinstance(models_data.get("models"), dict) else {}
    all_models_loaded = bool(models_map) and all(
        isinstance(info, dict) and str(info.get("status", "")).upper() == "LOADED"
        for info in models_map.values()
    )

    if not models_ok or not safety_ok or not all_models_loaded:
        return "degraded"

    return "available"


async def fetch_ai_combined_status(use_cache: bool = True) -> dict[str, Any]:
    if use_cache:
        cached = _get_cached("combined")
        if cached is not None:
            return cached

    async with httpx.AsyncClient(timeout=_build_timeout()) as client:
        health_data, models_data, safety_data = await asyncio.gather(
            _fetch_ml_json("/health", client=client),
            _fetch_ml_json("/models", client=client),
            _fetch_ml_json("/safety", client=client),
        )

    models_map = models_data.get("models") if isinstance(models_data.get("models"), dict) else {}
    overall_status = _compute_overall_status(health_data, models_data, safety_data)

    combined: dict[str, Any] = {
        "ai_server": health_data,
        "models": models_map,
        "models_metadata": {
            "available": bool(models_data.get("available")),
            "total_models": models_data.get("total_models"),
            "loaded_models": models_data.get("loaded_models"),
            "total_input_features": models_data.get("total_input_features"),
            "clinical_use_allowed": models_data.get("clinical_use_allowed"),
            **({"error": models_data["error"]} if "error" in models_data else {}),
        },
        "safety": safety_data,
        "overall_status": overall_status,
    }

    if use_cache:
        _set_cached("combined", combined)
    return combined
