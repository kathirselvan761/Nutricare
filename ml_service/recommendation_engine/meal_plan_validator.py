from safety_filter import filter_food_safety


def validate_meal_plan(profile, plan):
    errors = []
    warnings = []
    for meal in plan.get("meals", []):
        food = meal.get("food", {})
        safety = filter_food_safety(profile, food)
        if not safety["eligible"]:
            errors.append(
                {
                    "meal_type": meal.get("meal_type"),
                    "food_name": food.get("food_name"),
                    "reason": safety["reason"],
                }
            )
        warnings.extend(safety["warnings"])

    return {
        "valid": not errors,
        "errors": errors,
        "warnings": warnings,
        "clinical_use_allowed": False,
    }
