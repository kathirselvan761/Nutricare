"""
NutriCare AI - STEP 35 Unified Project Integration Package.

Connects the completed Multilingual NutriCare AI Chatbot with D:\\NutriCare_AI_ML
(unified food nutrition database, disease rule engine, food action analyzer,
meal planning, ML integrity/contracts, and backend/doctor/monitoring contracts).
"""

from chatbot.unified_integration.recommendation_bridge import RecommendationBridge
from chatbot.unified_integration.schemas import (
    FoodActionRequest,
    IntegratedCompleteRequest,
    IntegratedCompleteResponse,
    IntegratedFoodLogInput,
    IntegratedPatientInput,
)
from chatbot.unified_integration.unified_routes import router as unified_router
from chatbot.unified_integration.unified_service import UnifiedNutriCareService

__all__ = [
    "FoodActionRequest",
    "IntegratedCompleteRequest",
    "IntegratedCompleteResponse",
    "IntegratedFoodLogInput",
    "IntegratedPatientInput",
    "RecommendationBridge",
    "UnifiedNutriCareService",
    "unified_router",
]
