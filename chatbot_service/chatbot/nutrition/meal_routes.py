"""
NutriCare AI - STEP 18 Daily Meal Suggestion FastAPI Router.
"""

from __future__ import annotations

from fastapi import APIRouter

from chatbot.nutrition.meal_planner import DailyMealPlanner
from chatbot.nutrition.nutrition_schemas import DailyMealPlanRequest, DailyMealPlanResponse


router = APIRouter(tags=["Chatbot Nutrition & Meal Suggestions"])


@router.post("/meal-plan", response_model=DailyMealPlanResponse)
def generate_daily_meal_plan(request: DailyMealPlanRequest) -> DailyMealPlanResponse:
    """Generate allergy-safe, restriction-compliant South Indian educational meal suggestions."""
    return DailyMealPlanner.build_plan(request)
