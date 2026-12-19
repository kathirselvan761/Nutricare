def explain_food(food):
    missing = [
        field
        for field in [
            "energy_kcal",
            "protein_g",
            "carbohydrate_g",
            "fat_g",
            "fiber_g",
            "sodium_mg",
            "potassium_mg",
            "phosphorus_mg",
            "calcium_mg",
            "iron_mg",
        ]
        if food.get(field) is None
    ]
    return {
        "status": "SOURCE_GROUNDED_RESEARCH_EXPLANATION",
        "food_name": food.get("food_name"),
        "nutrition_basis": food.get("nutrition_basis"),
        "source_reference": food.get("source_reference"),
        "source_version": food.get("source_version"),
        "nutrition_source": food.get("nutrition_source"),
        "missing_nutrients": missing,
        "allergen_status": food.get("allergen_status"),
        "data_quality_status": food.get("data_quality_status"),
        "clinical_use_allowed": False,
        "notice": (
            "Nutrition values are source-based estimates and require "
            "qualified review before clinical use."
        ),
    }
