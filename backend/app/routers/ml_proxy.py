import os
from typing import Any

import httpx
from fastapi import APIRouter, Depends, HTTPException, status

from app.dependencies import get_current_patient
from app.models import User
from app.schemas.ml_proxy import (
    MLSyntheticCombinedPredictionRequest,
    MLSyntheticSinglePredictionRequest,
)

EXPECTED_ML_FEATURE_COUNTS = {
    "food_recommendation": 28,
    "dietary_compliance": 8,
    "health_trend": 14,
}

MODEL_EDUCATIONAL_NOTES = {
    "food_recommendation": (
        "Model 1 predicts synthetic food ordering likelihood (28 features). "
        "It does NOT measure nutritional suitability or clinical safety."
    ),
    "dietary_compliance": (
        "Model 2 predicts experimental weekly dietary compliance fraction (8 features). "
        "Requires verified upstream adherence formula before clinical use."
    ),
    "health_trend": (
        "Model 3 predicts experimental health trend class (14 features). "
        "Retains severe class-imbalance and target-leakage warnings; not diagnostic."
    ),
}

router = APIRouter(
    prefix="/api/ml",
    tags=["ML Research Gateway"],
)


class MLProxyClient:
    """Async HTTP client bridging Main Backend to the local ML & Recommendation service."""

    def __init__(
        self,
        *,
        base_url: str,
        research_api_key: str = "",
        recommendation_api_key: str = "",
        research_proxy_enabled: bool = False,
        timeout_seconds: float = 20.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.research_api_key = research_api_key.strip()
        self.recommendation_api_key = recommendation_api_key.strip()
        self.research_proxy_enabled = research_proxy_enabled
        self.timeout_seconds = timeout_seconds
        self.transport = transport

    async def _request(
        self,
        method: str,
        path: str,
        *,
        bearer_key: str = "",
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        headers = {"Accept": "application/json"}
        if json_body is not None:
            headers["Content-Type"] = "application/json"
        if bearer_key:
            headers["Authorization"] = f"Bearer {bearer_key}"
        try:
            async with httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self.timeout_seconds,
                transport=self.transport,
            ) as client:
                response = await client.request(method, path, headers=headers, json=json_body)
        except httpx.TimeoutException:
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="ML recommendation service timed out",
            )
        except httpx.RequestError:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="ML recommendation service is temporarily unreachable",
            )

        if response.status_code in (400, 401, 403, 404, 422, 429):
            try:
                detail = response.json().get("detail", f"ML service returned HTTP {response.status_code}")
            except Exception:
                detail = f"ML service returned HTTP {response.status_code}"
            headers_out = {}
            if response.status_code == 429 and "retry-after" in response.headers:
                headers_out["Retry-After"] = response.headers["retry-after"]
            raise HTTPException(
                status_code=response.status_code,
                detail=detail,
                headers=headers_out or None,
            )
        if response.status_code >= 400:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"ML service returned HTTP {response.status_code}",
            )
        return response.json()

    async def get_health(self) -> dict[str, Any]:
        return await self._request("GET", "/health")

    async def get_models(self) -> dict[str, Any]:
        return await self._request("GET", "/models")

    async def get_model_details(self, model_name: str) -> dict[str, Any]:
        return await self._request("GET", f"/models/{model_name}")

    async def get_safety(self) -> dict[str, Any]:
        return await self._request("GET", "/safety")

    async def predict(self, route_suffix: str, payload: dict[str, Any]) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/predict/{route_suffix}",
            bearer_key=self.research_api_key,
            json_body=payload,
        )

    async def get_supported_diseases(self) -> dict[str, Any]:
        return await self._request("GET", "/recommendation/supported-diseases")

    async def post_recommendation(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/recommendation/{path.lstrip('/')}",
            bearer_key=self.recommendation_api_key,
            json_body=payload,
        )


def get_ml_proxy_client() -> MLProxyClient:
    base_url = os.getenv("ML_SERVICE_URL", "").strip()
    if not base_url:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ML service is not configured",
        )
    return MLProxyClient(
        base_url=base_url,
        research_api_key=os.getenv("ML_RESEARCH_API_KEY", os.getenv("RESEARCH_API_KEY", "")),
        recommendation_api_key=os.getenv(
            "ML_RECOMMENDATION_API_KEY", os.getenv("RECOMMENDATION_API_KEY", "")
        ),
        research_proxy_enabled=(
            os.getenv("ALLOW_SYNTHETIC_ML_RESEARCH_PROXY", "false").strip().lower() == "true"
        ),
    )


def _enforce_synthetic_research_proxy(client: MLProxyClient, synthetic_data: bool) -> None:
    if not client.research_proxy_enabled or not client.research_api_key:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Live and research ML predictions remain locked until explicitly authorized.",
        )
    if synthetic_data is not True:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only explicit synthetic_data=true research test payloads are permitted.",
        )


@router.get("/status")
async def get_ml_status(
    _user: User = Depends(get_current_patient),
    client: MLProxyClient = Depends(get_ml_proxy_client),
):
    health = await client.get_health()
    models = await client.get_models()
    safety = await client.get_safety()
    return {
        "service_status": health.get("status", "unknown"),
        "total_models": models.get("total_models", 3),
        "loaded_models": models.get("loaded_models", 0),
        "total_input_features": models.get("total_input_features", 50),
        "models": models.get("models", {}),
        "safety": safety,
        "educational_notes": MODEL_EDUCATIONAL_NOTES,
        "research_proxy_enabled": client.research_proxy_enabled and bool(client.research_api_key),
        "live_patient_ml_predictions_allowed": False,
        "clinical_use_allowed": False,
    }


@router.get("/models/{model_name}")
async def get_ml_model_contract(
    model_name: str,
    _user: User = Depends(get_current_patient),
    client: MLProxyClient = Depends(get_ml_proxy_client),
):
    if model_name not in EXPECTED_ML_FEATURE_COUNTS:
        raise HTTPException(status_code=404, detail="Model not found")
    details = await client.get_model_details(model_name)
    expected_count = EXPECTED_ML_FEATURE_COUNTS[model_name]
    if details.get("feature_count") != expected_count:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Model {model_name} feature contract mismatch (expected {expected_count})",
        )
    details["clinical_use_allowed"] = False
    details["live_patient_ml_predictions_allowed"] = False
    details["educational_note"] = MODEL_EDUCATIONAL_NOTES[model_name]
    return details


@router.post("/research/predict/food")
async def predict_food_synthetic(
    payload: MLSyntheticSinglePredictionRequest,
    _user: User = Depends(get_current_patient),
    client: MLProxyClient = Depends(get_ml_proxy_client),
):
    _enforce_synthetic_research_proxy(client, payload.synthetic_data)
    res = await client.predict("food", payload.model_dump())
    res["clinical_use_allowed"] = False
    res["live_patient_ml_predictions_allowed"] = False
    res["patient_consumption_allowed"] = False
    return res


@router.post("/research/predict/compliance")
async def predict_compliance_synthetic(
    payload: MLSyntheticSinglePredictionRequest,
    _user: User = Depends(get_current_patient),
    client: MLProxyClient = Depends(get_ml_proxy_client),
):
    _enforce_synthetic_research_proxy(client, payload.synthetic_data)
    res = await client.predict("compliance", payload.model_dump())
    res["clinical_use_allowed"] = False
    res["live_patient_ml_predictions_allowed"] = False
    res["patient_consumption_allowed"] = False
    return res


@router.post("/research/predict/health")
async def predict_health_synthetic(
    payload: MLSyntheticSinglePredictionRequest,
    _user: User = Depends(get_current_patient),
    client: MLProxyClient = Depends(get_ml_proxy_client),
):
    _enforce_synthetic_research_proxy(client, payload.synthetic_data)
    res = await client.predict("health", payload.model_dump())
    res["clinical_use_allowed"] = False
    res["live_patient_ml_predictions_allowed"] = False
    res["patient_consumption_allowed"] = False
    return res


@router.post("/research/predict/all")
async def predict_all_synthetic(
    payload: MLSyntheticCombinedPredictionRequest,
    _user: User = Depends(get_current_patient),
    client: MLProxyClient = Depends(get_ml_proxy_client),
):
    _enforce_synthetic_research_proxy(client, payload.synthetic_data)
    res = await client.predict("all", payload.model_dump())
    res["clinical_use_allowed"] = False
    res["live_patient_ml_predictions_allowed"] = False
    res["patient_consumption_allowed"] = False
    return res
