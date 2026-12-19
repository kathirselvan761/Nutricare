import hashlib
import json
import math
import re

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = ROOT / "data" / "processed" / "recommendation"
FOUNDATION_DIR = (
    ROOT / "data" / "nutrition" / "USDA"
    / "Foundation" / "extracted"
)
OUTPUT_DIR = PROCESSED_DIR
REPORT_DIR = ROOT / "reports" / "recommendation"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)


NUTRIENT_MAP = {
    "energy_kcal": ("Energy", "KCAL"),
    "protein_g": ("Protein", "G"),
    "carbohydrate_g": ("Carbohydrate, by difference", "G"),
    "fat_g": ("Total lipid (fat)", "G"),
    "fiber_g": ("Fiber, total dietary", "G"),
    "total_sugar_g": ("Sugars, Total", "G"),
    "saturated_fat_g": ("Fatty acids, total saturated", "G"),
    "sodium_mg": ("Sodium, Na", "MG"),
    "potassium_mg": ("Potassium, K", "MG"),
    "phosphorus_mg": ("Phosphorus, P", "MG"),
    "calcium_mg": ("Calcium, Ca", "MG"),
    "iron_mg": ("Iron, Fe", "MG"),
    "cholesterol_mg": ("Cholesterol", "MG"),
}


def normalize_name(value):
    if pd.isna(value):
        return None
    return re.sub(r"[^a-z0-9]+", " ", str(value).strip().lower()).strip()


def write_csv(dataframe, filename):
    path = OUTPUT_DIR / filename
    temporary = path.with_suffix(".tmp")
    dataframe.to_csv(temporary, index=False, encoding="utf-8-sig")
    temporary.replace(path)
    return path


def write_json(path, data):
    path.write_text(
        json.dumps(data, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )


def find_file(filename):
    matches = list(FOUNDATION_DIR.rglob(filename))
    if len(matches) != 1:
        raise FileNotFoundError(
            f"Expected one {filename}, found {len(matches)}"
        )
    return matches[0]


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def pick_nutrient(nutrients, nutrient_name, unit):
    matches = nutrients[
        (nutrients["nutrient_name"] == nutrient_name)
        & (nutrients["nutrient_unit"] == unit)
        & nutrients["amount"].notna()
    ]
    if matches.empty:
        return None, False
    values = pd.to_numeric(matches["amount"], errors="coerce").dropna()
    if values.empty:
        return None, False
    distinct = values.drop_duplicates()
    if len(distinct) == 1:
        return float(distinct.iloc[0]), False
    return None, True


def build_indb_records():
    records = pd.read_csv(
        PROCESSED_DIR / "indb_recipe_records.csv",
        low_memory=False,
    )
    output = []
    for _, row in records.iterrows():
        recipe_code = str(row["recipe_code"])
        output.append(
            {
                "food_id": f"INDB:{recipe_code}",
                "source_food_id": recipe_code,
                "food_name": row["recipe_name"],
                "normalized_food_name": normalize_name(row["recipe_name"]),
                "aliases": json.dumps(
                    [
                        value
                        for value in [
                            row.get("source_recipe_name"),
                        ]
                        if isinstance(value, str) and value.strip()
                    ]
                ),
                "food_category": "recipe",
                "cuisine_type": "Indian",
                "preparation_method": None,
                "ingredients": None,
                "serving_size_g": None,
                "serving_unit": row.get("servings_unit"),
                "no_of_servings": row.get("no_of_servings"),
                "nutrition_basis": "per_100g",
                "energy_kcal": row.get("energy_kcal"),
                "protein_g": row.get("protein_g"),
                "carbohydrate_g": row.get("carb_g"),
                "fat_g": row.get("fat_g"),
                "fiber_g": row.get("fibre_g"),
                "total_sugar_g": None,
                "free_sugar_g": row.get("freesugar_g"),
                "added_sugar_g": None,
                "saturated_fat_g": (
                    float(row["sfa_mg"]) / 1000.0
                    if pd.notna(row.get("sfa_mg"))
                    else None
                ),
                "sodium_mg": row.get("sodium_mg"),
                "potassium_mg": row.get("potassium_mg"),
                "phosphorus_mg": row.get("phosphorus_mg"),
                "calcium_mg": row.get("calcium_mg"),
                "iron_mg": row.get("iron_mg"),
                "cholesterol_mg": row.get("cholesterol_mg"),
                "glycemic_index": None,
                "diet_type": None,
                "allergens": None,
                "allergen_status": "NOT_ESTABLISHED",
                "nutrition_source": "Indian Nutrient Databank",
                "source_reference": (
                    "data/nutrition/INDB/extracted/"
                    "Indian-Nutrient-Databank-INDB--main/README.md"
                ),
                "source_version": "provided local INDB dataset",
                "source_license": "NOT_VERIFIED",
                "data_quality_status": (
                    "VALID_RECIPE_NUTRITION"
                    if row.get("ingredient_reference_status") == "RESOLVED"
                    else "PARTIAL_INGREDIENT_REFERENCES"
                ),
                "research_eligibility": "ELIGIBLE_RESEARCH",
                "nutrition_verified": False,
                "clinical_use_allowed": False,
                "energy_kcal_per_serving": row.get(
                    "energy_kcal_per_serving"
                ),
                "protein_g_per_serving": row.get(
                    "protein_g_per_serving"
                ),
                "carbohydrate_g_per_serving": row.get(
                    "carbohydrate_g_per_serving"
                ),
                "fat_g_per_serving": row.get(
                    "fat_g_per_serving"
                ),
                "fiber_g_per_serving": row.get(
                    "fiber_g_per_serving"
                ),
                "free_sugar_g_per_serving": row.get(
                    "free_sugar_g_per_serving"
                ),
                "saturated_fat_g_per_serving": row.get(
                    "saturated_fat_g_per_serving"
                ),
                "sodium_mg_per_serving": row.get(
                    "sodium_mg_per_serving"
                ),
                "potassium_mg_per_serving": row.get(
                    "potassium_mg_per_serving"
                ),
                "phosphorus_mg_per_serving": row.get(
                    "phosphorus_mg_per_serving"
                ),
                "calcium_mg_per_serving": row.get(
                    "calcium_mg_per_serving"
                ),
                "iron_mg_per_serving": row.get(
                    "iron_mg_per_serving"
                ),
                "cholesterol_mg_per_serving": row.get(
                    "cholesterol_mg_per_serving"
                ),
                "per_serving_source": "INDB.xlsx",
                "ingredient_reference_status": row.get(
                    "ingredient_reference_status"
                ),
                "allergen_safety_status": "NOT_ESTABLISHED",
            }
        )
    return pd.DataFrame(output)


def build_usda_records():
    food = pd.read_csv(
        PROCESSED_DIR / "usda_foundation_food_records.csv",
        low_memory=False,
    )
    nutrients = pd.read_csv(
        PROCESSED_DIR / "usda_foundation_nutrient_records.csv",
        low_memory=False,
    )
    category = pd.read_csv(
        find_file("food_category.csv"),
        low_memory=False,
    )
    category_lookup = category.set_index("id")["description"]
    portions = pd.read_csv(
        find_file("food_portion.csv"),
        low_memory=False,
    )
    portion_lookup = portions[
        portions["fdc_id"].isin(food["fdc_id"])
    ].groupby("fdc_id")

    output = []
    conflicts = []
    for _, food_row in food.iterrows():
        fdc_id = int(food_row["fdc_id"])
        food_nutrients = nutrients[nutrients["fdc_id"] == fdc_id]
        values = {}
        has_conflict = False
        for field, (name, unit) in NUTRIENT_MAP.items():
            value, conflict = pick_nutrient(
                food_nutrients,
                name,
                unit,
            )
            values[field] = value
            has_conflict = has_conflict or conflict
            if conflict:
                conflicts.append(
                    {
                        "source": "USDA_Foundation",
                        "source_food_id": fdc_id,
                        "field": field,
                        "nutrient_name": name,
                        "nutrient_unit": unit,
                        "reason": "CONFLICTING_MEASUREMENTS",
                    }
                )

        serving_size_g = None
        serving_unit = None
        if fdc_id in portion_lookup.groups:
            portion_rows = portion_lookup.get_group(fdc_id)
            gram_weights = (
                pd.to_numeric(
                    portion_rows["gram_weight"],
                    errors="coerce",
                )
                .dropna()
                .drop_duplicates()
            )
            if len(gram_weights) == 1:
                serving_size_g = float(gram_weights.iloc[0])
            descriptions = (
                portion_rows["portion_description"]
                .dropna()
                .astype(str)
                .drop_duplicates()
            )
            if len(descriptions) == 1:
                serving_unit = descriptions.iloc[0]

        per_serving = {}
        for field, value in values.items():
            if value is None or serving_size_g is None:
                per_serving[f"{field}_per_serving"] = None
            else:
                per_serving[f"{field}_per_serving"] = (
                    float(value) * float(serving_size_g) / 100.0
                )

        category_id = food_row.get("food_category_id")
        category_name = (
            category_lookup.get(category_id)
            if pd.notna(category_id)
            else None
        )
        output.append(
            {
                "food_id": f"USDA_FND:{fdc_id}",
                "source_food_id": str(fdc_id),
                "food_name": food_row["description"],
                "normalized_food_name": normalize_name(
                    food_row["description"]
                ),
                "aliases": "[]",
                "food_category": category_name,
                "cuisine_type": None,
                "preparation_method": None,
                "ingredients": None,
                "serving_size_g": serving_size_g,
                "serving_unit": serving_unit,
                "nutrition_basis": "per_100g",
                **values,
                "glycemic_index": None,
                "diet_type": None,
                "allergens": None,
                "allergen_status": "NOT_ESTABLISHED",
                "nutrition_source": "USDA FoodData Central Foundation",
                "source_reference": (
                    "https://fdc.nal.usda.gov/fdc-app.html"
                    f"#/food-details/{fdc_id}/nutrients"
                ),
                "source_version": "2026-10-29",
                "source_license": "NOT_VERIFIED",
                "data_quality_status": (
                    "CONFLICTING_MEASUREMENTS"
                    if has_conflict
                    else "VALID_REFERENCES"
                ),
                "research_eligibility": "ELIGIBLE_RESEARCH",
                "nutrition_verified": False,
                "clinical_use_allowed": False,
                **per_serving,
                "per_serving_source": (
                    "CALCULATED_FROM_PER_100G_AND_SERVING_SIZE"
                    if serving_size_g is not None
                    else None
                ),
                "ingredient_reference_status": None,
                "allergen_safety_status": "NOT_ESTABLISHED",
            }
        )

    return pd.DataFrame(output), conflicts


def build_aliases(unified):
    rows = []
    for _, row in unified.iterrows():
        aliases = json.loads(row["aliases"])
        for alias in aliases:
            rows.append(
                {
                    "food_id": row["food_id"],
                    "alias": alias,
                    "normalized_alias": normalize_name(alias),
                    "alias_type": "source_name",
                    "verification_status": "SOURCE_PROVIDED",
                }
            )
    return pd.DataFrame(rows)


def build_ingredients():
    resolved = pd.read_csv(
        PROCESSED_DIR / "indb_resolved_records.csv",
        low_memory=False,
    )
    unresolved = pd.read_csv(
        PROCESSED_DIR / "indb_unresolved_records.csv",
        low_memory=False,
    )
    ingredients = pd.concat(
        [resolved, unresolved],
        ignore_index=True,
        sort=False,
    )
    ingredients["food_id"] = ingredients["recipe_code"].map(
        lambda value: f"INDB:{value}"
    )
    return ingredients


def build_serving_sizes(indb, usda):
    rows = []
    for _, row in indb.iterrows():
        rows.append(
            {
                "food_id": row["food_id"],
                "source": "INDB",
                "serving_size_g": None,
                "serving_unit": row["serving_unit"],
                "serving_count": row.get("no_of_servings"),
                "basis": "SOURCE_PER_SERVING",
                "verification_status": "SOURCE_PROVIDED_NOT_GRAM_CONVERTED",
            }
        )
    for _, row in usda.iterrows():
        rows.append(
            {
                "food_id": row["food_id"],
                "source": "USDA_Foundation",
                "serving_size_g": row["serving_size_g"],
                "serving_unit": row["serving_unit"],
                "serving_count": 1,
                "basis": "PER_100G",
                "verification_status": (
                    "ONE_DISTINCT_GRAM_WEIGHT"
                    if pd.notna(row["serving_size_g"])
                    else "NO_UNIQUE_GRAM_WEIGHT"
                ),
            }
        )
    return pd.DataFrame(rows)


def build_quarantine():
    indb = pd.read_csv(
        PROCESSED_DIR / "indb_unresolved_records.csv",
        low_memory=False,
    )
    usda = pd.read_csv(
        PROCESSED_DIR / "usda_unresolved_nutrients.csv",
        low_memory=False,
    )
    rows = []
    for _, row in indb.iterrows():
        rows.append(
            {
                "source": "INDB",
                "source_record_id": row.get("recipe_code"),
                "source_file": "recipes.xlsx",
                "reason": "UNRESOLVED_INGREDIENT_REFERENCE",
                "status": "QUARANTINED",
                "calculation_eligible": False,
                "allergen_safety_eligible": False,
            }
        )
    for _, row in usda.iterrows():
        rows.append(
            {
                "source": "USDA_Foundation",
                "source_record_id": row.get("id"),
                "source_file": "food_nutrient.csv",
                "reason": "UNRESOLVED_NUTRIENT_ID_2066",
                "status": "QUARANTINED",
                "calculation_eligible": False,
                "allergen_safety_eligible": False,
            }
        )
    return pd.DataFrame(rows)


def build_data_dictionary():
    fields = [
        "food_id",
        "source_food_id",
        "food_name",
        "normalized_food_name",
        "aliases",
        "food_category",
        "cuisine_type",
        "preparation_method",
        "ingredients",
        "serving_size_g",
        "serving_unit",
        "nutrition_basis",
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
        "glycemic_index",
        "diet_type",
        "allergens",
        "allergen_status",
        "nutrition_source",
        "source_reference",
        "source_version",
        "source_license",
        "data_quality_status",
        "research_eligibility",
        "nutrition_verified",
        "clinical_use_allowed",
    ]
    return {
        field: {
            "description": f"Unified nutrition field: {field}",
            "missing_policy": "NULL_WHEN_SOURCE_DOES_NOT_SUPPORT_VALUE",
            "clinical_status": "NOT_CLINICALLY_VERIFIED",
        }
        for field in fields
    }


def main():
    indb = build_indb_records()
    usda, conflicts = build_usda_records()
    unified = pd.concat([indb, usda], ignore_index=True, sort=False)

    aliases = build_aliases(unified)
    ingredients = build_ingredients()
    serving_sizes = build_serving_sizes(indb, usda)
    quarantine = build_quarantine()

    unified_path = write_csv(unified, "unified_food_nutrition.csv")
    aliases_path = write_csv(aliases, "food_aliases.csv")
    ingredients_path = write_csv(ingredients, "food_ingredients.csv")
    serving_path = write_csv(serving_sizes, "food_serving_sizes.csv")
    quarantine_path = write_csv(
        quarantine,
        "quarantined_nutrition_records.csv",
    )

    parquet_path = OUTPUT_DIR / "food_nutrition.parquet"
    unified.to_parquet(parquet_path, index=False)

    source_register = {
        "INDB": {
            "source_name": "Indian Nutrient Databank",
            "source_reference": (
                "data/nutrition/INDB/extracted/"
                "Indian-Nutrient-Databank-INDB--main/README.md"
            ),
            "source_license": "NOT_VERIFIED",
            "record_count": len(indb),
            "clinical_use_allowed": False,
        },
        "USDA_Foundation": {
            "source_name": "USDA FoodData Central Foundation",
            "source_reference": "https://fdc.nal.usda.gov/",
            "source_version": "2026-10-29",
            "source_license": "NOT_VERIFIED",
            "record_count": len(usda),
            "clinical_use_allowed": False,
        },
    }
    quality_report = {
        "project": "NutriCare AI",
        "step": "Unified Nutrition Quality",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "unified_record_count": len(unified),
        "indb_record_count": len(indb),
        "usda_foundation_record_count": len(usda),
        "quarantined_record_count": len(quarantine),
        "nutrient_conflict_count": len(conflicts),
        "missing_field_counts": {
            field: int(unified[field].isna().sum())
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
        },
        "clinical_use_allowed": False,
        "nutrition_verified": False,
        "status": "RESEARCH_CANDIDATE_DATABASE",
    }

    write_json(
        OUTPUT_DIR / "nutrition_source_register.json",
        source_register,
    )
    write_json(
        OUTPUT_DIR / "nutrition_data_dictionary.json",
        build_data_dictionary(),
    )
    write_json(
        OUTPUT_DIR / "nutrition_quality_report.json",
        quality_report,
    )
    write_json(
        REPORT_DIR / "nutrition_database_build_report.json",
        {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "unified_csv": str(unified_path.relative_to(ROOT)),
            "parquet": str(parquet_path.relative_to(ROOT)),
            "aliases": str(aliases_path.relative_to(ROOT)),
            "ingredients": str(ingredients_path.relative_to(ROOT)),
            "serving_sizes": str(serving_path.relative_to(ROOT)),
            "quarantine": str(quarantine_path.relative_to(ROOT)),
            "record_count": len(unified),
            "nutrient_conflict_count": len(conflicts),
            "clinical_use_allowed": False,
        },
    )
    print(
        f"Unified database built: {len(unified)} records; "
        f"quarantined: {len(quarantine)}"
    )


if __name__ == "__main__":
    main()
