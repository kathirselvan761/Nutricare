from datetime import datetime, timedelta, timezone

from meal_plan_generator import generate_daily_meal_plan


def generate_weekly_meal_plan(profile, food_logs, catalogue=None):
    daily = generate_daily_meal_plan(
        profile,
        food_logs,
        catalogue,
    )
    if daily["status"] != "REVIEW_REQUIRED":
        return {
            "status": "INSUFFICIENT_EVIDENCE",
            "mode": "RESEARCH_ONLY",
            "days": [],
            "reason": daily["reason"],
            "clinical_use_allowed": False,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    start_date = datetime.now(timezone.utc).date()
    days = []
    for day_index in range(7):
        meals = []
        for meal_index, meal in enumerate(daily["meals"]):
            rotated = dict(meal)
            rotated["meal_sequence"] = (
                day_index + meal_index
            ) % len(daily["meals"])
            meals.append(rotated)
        days.append(
            {
                "date": (
                    start_date + timedelta(days=day_index)
                ).isoformat(),
                "status": "REVIEW_REQUIRED",
                "meals": meals,
            }
        )

    return {
        "status": "REVIEW_REQUIRED",
        "mode": "RESEARCH_ONLY",
        "days": days,
        "clinical_use_allowed": False,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
