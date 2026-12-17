from typing import Any, Optional

import httpx

from app.config import (
    AI_CONNECT_TIMEOUT_SECONDS,
    AI_READ_TIMEOUT_SECONDS,
    ML_API_KEY,
    ML_MODEL_BASE_URL,
)


class MLClientError(Exception):
    """Raised when an external ML inference request fails safely."""

    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


class MLClient:
    """Async HTTP client for external NutriCare ML prediction endpoints."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        connect_timeout: float = AI_CONNECT_TIMEOUT_SECONDS,
        read_timeout: float = AI_READ_TIMEOUT_SECONDS,
    ):
        self.base_url = (base_url or ML_MODEL_BASE_URL).strip().rstrip("/")
        self.api_key = api_key if api_key is not None else ML_API_KEY
        self.timeout = httpx.Timeout(
            connect=connect_timeout,
            read=read_timeout,
            write=15.0,
            pool=10.0,
        )

    def _build_headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    async def _post_predict(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.post(
                    url,
                    json=payload,
                    headers=self._build_headers(),
                )
            except httpx.TimeoutException:
                raise MLClientError(504, "ML inference request timed out")
            except httpx.RequestError:
                raise MLClientError(503, "Unable to reach ML inference server")

        if response.status_code in (401, 403):
            raise MLClientError(502, "ML server rejected inference authentication")
        if response.status_code == 422:
            raise MLClientError(422, "ML server rejected input feature payload")
        if response.status_code >= 400:
            raise MLClientError(502, f"ML server returned HTTP {response.status_code}")

        try:
            data = response.json()
        except ValueError:
            raise MLClientError(502, "Invalid JSON response from ML server")

        if not isinstance(data, dict):
            raise MLClientError(502, "Unexpected response format from ML server")

        return data

    async def predict_food(
        self,
        features: dict[str, Any],
        synthetic_data: bool = True,
    ) -> dict[str, Any]:
        return await self._post_predict(
            "/predict/food",
            {"synthetic_data": synthetic_data, "features": features},
        )

    async def predict_compliance(
        self,
        features: dict[str, Any],
        synthetic_data: bool = True,
    ) -> dict[str, Any]:
        return await self._post_predict(
            "/predict/compliance",
            {"synthetic_data": synthetic_data, "features": features},
        )

    async def predict_health(
        self,
        features: dict[str, Any],
        synthetic_data: bool = True,
    ) -> dict[str, Any]:
        return await self._post_predict(
            "/predict/health",
            {"synthetic_data": synthetic_data, "features": features},
        )

    async def predict_all(
        self,
        food: dict[str, Any],
        compliance: dict[str, Any],
        health: dict[str, Any],
        synthetic_data: bool = True,
    ) -> dict[str, Any]:
        return await self._post_predict(
            "/predict/all",
            {
                "synthetic_data": synthetic_data,
                "food": food,
                "compliance": compliance,
                "health": health,
            },
        )
