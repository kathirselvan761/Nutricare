from datetime import datetime, timezone


def calculate_descriptive_adherence(
    planned_meals,
    completed_meals,
    replacements=None,
    weight_history=None,
):
    planned = len(planned_meals)
    completed = len(completed_meals)
    completion_rate = (
        completed / planned
        if planned > 0
        else None
    )
    replacements = replacements or []
    weight_history = weight_history or []

    bmi_history = []
    for item in weight_history:
        height_cm = item.get("height_cm")
        weight_kg = item.get("weight_kg")
        if height_cm and weight_kg:
            height_m = float(height_cm) / 100.0
            bmi_history.append(
                {
                    "date": item.get("date"),
                    "bmi": round(
                        float(weight_kg) / (height_m * height_m),
                        2,
                    ),
                }
            )

    return {
        "status": "DESCRIPTIVE_MONITORING",
        "metric_definition": {
            "meal_plan_completion_rate": (
                "completed_meals / planned_meals"
            ),
            "original_compliance_formula": "NOT_REPRODUCED",
        },
        "planned_meal_count": planned,
        "completed_meal_count": completed,
        "meal_plan_completion_rate": (
            round(completion_rate, 4)
            if completion_rate is not None
            else None
        ),
        "replacement_count": len(replacements),
        "replacement_records": replacements,
        "bmi_history": bmi_history,
        "experimental_ml_predictions": "NOT_USED",
        "clinical_use_allowed": False,
        "calculated_at": datetime.now(timezone.utc).isoformat(),
    }
