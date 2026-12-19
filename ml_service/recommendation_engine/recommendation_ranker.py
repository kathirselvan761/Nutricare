import re


def normalize(value):
    return re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower()).strip("_")


def rank_candidate(profile, food):
    components = {}
    components["disease_rule_compatibility"] = 0.5

    patient_cuisine = {
        normalize(value)
        for value in profile.get("cuisine_preference", [])
    }
    food_cuisine = normalize(food.get("cuisine_type"))
    components["cuisine_preference"] = (
        1.0 if food_cuisine in patient_cuisine else 0.5
    )

    patient_preferences = {
        normalize(value)
        for value in profile.get("dietary_preferences", [])
    }
    diet_type = normalize(food.get("diet_type"))
    components["dietary_preference"] = (
        1.0
        if not patient_preferences
        or diet_type in patient_preferences
        else 0.0
    )

    required_fields = [
        "energy_kcal",
        "protein_g",
        "carbohydrate_g",
        "fat_g",
        "fiber_g",
    ]
    available = sum(
        food.get(field) is not None
        for field in required_fields
    )
    components["nutrient_completeness"] = available / len(required_fields)

    components["research_eligibility"] = (
        1.0
        if food.get("research_eligibility") == "ELIGIBLE_RESEARCH"
        else 0.0
    )

    weights = {
        "disease_rule_compatibility": 0.35,
        "cuisine_preference": 0.15,
        "dietary_preference": 0.20,
        "nutrient_completeness": 0.20,
        "research_eligibility": 0.10,
    }
    score = sum(
        components[name] * weight
        for name, weight in weights.items()
    )
    return {
        "score": round(score, 4),
        "score_type": "TRANSPARENT_RESEARCH_RANK",
        "clinical_probability": False,
        "components": components,
        "weights": weights,
    }
