import math


NUTRIENT_FIELDS = [
    "energy_kcal",
    "protein_g",
    "carbohydrate_g",
    "fat_g",
    "fiber_g",
    "total_sugar_g",
    "free_sugar_g",
    "added_sugar_g",
    "saturated_fat_g",
    "sodium_mg",
    "potassium_mg",
    "phosphorus_mg",
    "calcium_mg",
    "iron_mg",
    "cholesterol_mg",
]


def calculate_nutrients(food, quantity_g):
    if not isinstance(quantity_g, (int, float)) or isinstance(quantity_g, bool):
        raise ValueError("quantity_g must be numeric")
    if not math.isfinite(quantity_g) or quantity_g <= 0:
        raise ValueError("quantity_g must be finite and greater than zero")

    basis = str(food.get("nutrition_basis", "")).strip().lower()
    serving_size_g = food.get("serving_size_g")
    if basis == "per_100g":
        factor = quantity_g / 100.0
    elif basis == "per_serving":
        if serving_size_g is None or float(serving_size_g) <= 0:
            raise ValueError(
                "serving_size_g is required for per-serving nutrition"
            )
        factor = quantity_g / float(serving_size_g)
    else:
        raise ValueError(f"Unsupported nutrition basis: {basis}")

    nutrients = {}
    missing = []
    for field in NUTRIENT_FIELDS:
        value = food.get(field)
        if value is None or value == "":
            missing.append(field)
            continue
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            missing.append(field)
            continue
        if not math.isfinite(numeric):
            missing.append(field)
            continue
        nutrients[field] = round(numeric * factor, 3)

    return {
        "nutrients": nutrients,
        "missing_nutrients": missing,
        "nutrition_basis": basis,
        "quantity_g": quantity_g,
        "factor": factor,
    }
