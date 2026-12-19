from collections import defaultdict
from datetime import datetime, timezone

from food_matching import match_food
from nutrient_calculation import calculate_nutrients
from portion_conversion import (
    PortionConversionError,
    convert_quantity_to_grams,
)


DISEASE_NUTRIENT_CONCERNS = {
    "type2_diabetes": [
        "carbohydrate_g",
        "added_sugar_g",
        "free_sugar_g",
    ],
    "prediabetes": [
        "carbohydrate_g",
        "added_sugar_g",
    ],
    "hypertension": ["sodium_mg"],
    "masld": ["added_sugar_g", "saturated_fat_g"],
    "obesity": ["energy_kcal"],
    "high_cholesterol": ["saturated_fat_g"],
    "cardiovascular_disease": ["sodium_mg", "saturated_fat_g"],
    "chronic_kidney_disease": [
        "potassium_mg",
        "phosphorus_mg",
        "sodium_mg",
    ],
}

CONDITION_ALIASES = {
    "type_2_diabetes": "type2_diabetes",
    "diabetes": "type2_diabetes",
    "t2dm": "type2_diabetes",
    "pre_diabetes": "prediabetes",
    "prediabetes": "prediabetes",
    "high_blood_pressure": "hypertension",
    "hypertension": "hypertension",
    "fatty_liver": "masld",
    "masld": "masld",
    "obesity": "obesity",
    "high_cholesterol": "high_cholesterol",
    "cholesterol": "high_cholesterol",
    "heart_disease": "cardiovascular_disease",
    "cardiovascular_disease": "cardiovascular_disease",
    "ckd": "chronic_kidney_disease",
    "kidney_disease": "chronic_kidney_disease",
    "chronic_kidney_disease": "chronic_kidney_disease",
}


def _meal_key(entry):
    return (
        str(entry.get("meal_date", "")),
        str(entry.get("meal_type", "unspecified")),
    )


def analyze_current_food(profile, food_logs, catalogue):
    if not isinstance(food_logs, list):
        raise ValueError("food_logs must be a list")

    analysed = []
    meal_totals = defaultdict(lambda: defaultdict(float))
    daily_totals = defaultdict(float)
    unmatched = []
    ambiguous = []
    missing_information = []
    disease_concerns = defaultdict(list)

    for entry in food_logs:
        food_name = entry.get("food_name")
        match = match_food(food_name, catalogue)
        result = {
            "meal_date": entry.get("meal_date"),
            "meal_type": entry.get("meal_type"),
            "meal_time": entry.get("meal_time"),
            "food_name": food_name,
            "quantity": entry.get("quantity"),
            "quantity_unit": entry.get("quantity_unit"),
            "preparation_method": entry.get("preparation_method"),
            "match_status": match["match_status"],
            "match_method": match["match_method"],
            "candidates": match["candidates"],
        }

        if match["match_status"] != "MATCHED":
            if match["match_status"] == "AMBIGUOUS":
                ambiguous.append(result)
            else:
                unmatched.append(result)
            analysed.append(result)
            continue

        food = match["food"]
        try:
            quantity_g = convert_quantity_to_grams(
                entry.get("quantity"),
                entry.get("quantity_unit"),
                food,
            )
            calculation = calculate_nutrients(food, quantity_g)
        except (PortionConversionError, ValueError) as error:
            result["error"] = str(error)
            result["review_required"] = True
            missing_information.append(
                {
                    "food_name": food_name,
                    "reason": str(error),
                }
            )
            analysed.append(result)
            continue

        result.update(
            {
                "food_id": food.get("food_id"),
                "quantity_g": quantity_g,
                "nutrients": calculation["nutrients"],
                "missing_nutrients": calculation["missing_nutrients"],
                "nutrition_basis": calculation["nutrition_basis"],
                "nutrition_source": food.get("nutrition_source"),
                "source_reference": food.get("source_reference"),
                "review_required": bool(
                    calculation["missing_nutrients"]
                ),
            }
        )
        analysed.append(result)

        key = _meal_key(entry)
        for nutrient, value in calculation["nutrients"].items():
            meal_totals[key][nutrient] += value
            daily_totals[nutrient] += value

    conditions = profile.get("diagnosed_conditions", [])
    condition_keys = {
        CONDITION_ALIASES.get(
            str(condition).strip().lower().replace(" ", "_"),
            str(condition).strip().lower().replace(" ", "_"),
        )
        for condition in conditions
    }
    for condition in condition_keys:
        for nutrient in DISEASE_NUTRIENT_CONCERNS.get(condition, []):
            if daily_totals.get(nutrient):
                disease_concerns[condition].append(
                    {
                        "nutrient": nutrient,
                        "estimated_daily_total": round(
                            daily_totals[nutrient],
                            3,
                        ),
                        "status": "ESTIMATE_ONLY",
                    }
                )

    meal_summary = []
    for (meal_date, meal_type), nutrients in meal_totals.items():
        meal_summary.append(
            {
                "meal_date": meal_date,
                "meal_type": meal_type,
                "nutrients": {
                    key: round(value, 3)
                    for key, value in nutrients.items()
                },
            }
        )

    return {
        "status": "CURRENT_FOOD_ANALYSIS_COMPLETE",
        "analysed_foods": analysed,
        "meal_summary": meal_summary,
        "daily_nutrient_summary": {
            key: round(value, 3)
            for key, value in daily_totals.items()
        },
        "unmatched_foods": unmatched,
        "ambiguous_foods": ambiguous,
        "missing_information": missing_information,
        "disease_specific_concerns": dict(disease_concerns),
        "review_required": bool(
            unmatched
            or ambiguous
            or missing_information
        ),
        "clinical_notice": (
            "Estimated from food logs; not a nutritional deficiency diagnosis."
        ),
        "analysed_at": datetime.now(timezone.utc).isoformat(),
    }
