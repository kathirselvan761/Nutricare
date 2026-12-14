from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel


class ResearchPredictionRequest(BaseModel):
    patient_id: Optional[UUID] = None
    synthetic_data: bool = True
    override_features: Optional[dict[str, Any]] = None


class ResearchPredictionResponse(BaseModel):
    patient_id: UUID
    model_name: str
    research_only: bool = True
    prediction_status: str
    execution_time: float
    prediction_result: dict[str, Any]
    safety_notice: str
