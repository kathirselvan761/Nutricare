from datetime import datetime, timezone

from food_recommendation import recommend_foods
from meal_plan_validator import validate_meal_plan


MEAL_TYPES = [
    "breakfast",
    "mid_morning",
    "lunch",
    "evening_snack",
    "dinner",
]


def generate_daily_meal_plan(profile, food_logs, catalogue=None):
    recommendation = recommend_foods(
        profile,
        food_logs,
        catalogue,
    )
    if recommendation["status"] != "REVIEW_REQUIRED":
        return {
            "status": "INSUFFICIENT_EVIDENCE",
            "mode": "RESEARCH_ONLY",
            "meals": [],
            "reason": (
                "No eligible research candidates were available."
            ),
            "clinical_use_allowed": False,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    candidates = recommendation["recommendations"]
    meals = []
    for index, meal_type in enumerate(MEAL_TYPES):
        candidate = candidates[index % len(candidates)]
        meals.append(
            {
                "meal_type": meal_type,
                "food_id": candidate["food_id"],
                "food_name": candidate["food_name"],
                "status": "REVIEW_REQUIRED",
                "source_reference": candidate["source_reference"],
                "ranking": candidate["ranking"],
                "food": candidate["food"],
            }
        )

    plan = {
        "status": "REVIEW_REQUIRED",
        "mode": "RESEARCH_ONLY",
        "meals": meals,
        "clinical_use_allowed": False,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    plan["validation"] = validate_meal_plan(
        recommendation["patient_profile"],
        plan,
    )
    return plan
