import re


def normalize(value):
    return re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower()).strip("_")


def filter_food_safety(profile, food):
    warnings = []
    allergen_status = normalize(
        food.get("allergen_status", "NOT_ESTABLISHED")
    )
    if allergen_status in {"not_established", "unknown", "missing"}:
        return {
            "eligible": False,
            "action": "BLOCK",
            "reason": "Allergen status is not established.",
            "warnings": [
                "Unknown allergen status is blocked rather than assumed safe."
            ],
        }

    patient_allergies = {
        normalize(value)
        for value in profile.get("allergies", [])
    }
    food_allergens = {
        normalize(value)
        for value in str(food.get("allergens", "")).split(",")
        if value.strip()
    }
    conflicts = sorted(patient_allergies.intersection(food_allergens))
    if conflicts:
        return {
            "eligible": False,
            "action": "AVOID",
            "reason": "Food allergen conflicts with patient allergy.",
            "warnings": [
                f"Conflicting allergen: {value}" for value in conflicts
            ],
        }

    if profile.get("current_medications"):
        warnings.append(
            "Medication-related dietary precautions require review."
        )

    return {
        "eligible": True,
        "action": "REVIEW_REQUIRED",
        "reason": "No hard allergy conflict detected.",
        "warnings": warnings,
    }
