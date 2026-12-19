import hashlib
import json
import re

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
INDB_DIR = ROOT / "data" / "nutrition" / "INDB" / "extracted"
PROCESSED_DIR = ROOT / "data" / "processed" / "recommendation"
REPORT_DIR = ROOT / "reports" / "recommendation"
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)


def find_file(filename):
    matches = list(INDB_DIR.rglob(filename))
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


def normalize_identifier(value):
    if pd.isna(value):
        return ""
    return re.sub(r"\s+", "", str(value).strip()).upper()


def read_excel(filename, sheet):
    return pd.read_excel(
        find_file(filename),
        sheet_name=sheet,
        engine="openpyxl",
    )


def source_mapping(source_df, source_name):
    mapping = {}
    for _, row in source_df.iterrows():
        normalized = normalize_identifier(row.get("food_code"))
        original = normalize_identifier(row.get("food_code_org"))
        record = {
            "source_name": source_name,
            "source_food_code": row.get("food_code"),
            "source_food_code_org": row.get("food_code_org"),
            "source_food_name": row.get("food_name"),
            "source_primary_reference": row.get("primarysource"),
        }
        if normalized:
            mapping.setdefault(normalized, record)
        if original:
            mapping.setdefault(original, record)
    return mapping


def classify_ingredient(row, source_lookup):
    normalized = normalize_identifier(row.get("food_code"))
    original = normalize_identifier(row.get("food_code_org"))
    match = source_lookup.get(normalized) or source_lookup.get(original)
    if match:
        return "RESOLVED", match
    if pd.isna(row.get("food_code")) and pd.isna(row.get("food_code_org")):
        return "UNRESOLVED", {}
    return "UNRESOLVED", {}


def build_recipe_records(indb, names, servings, recipes):
    recipe_names = names.set_index("recipe_code")
    recipe_servings = servings.set_index("recipe_code")
    ingredient_status = (
        recipes.groupby("recipe_code")
        .agg(
            ingredient_rows=("recipe_code", "size"),
            resolved_rows=("reference_status", lambda values: (values == "RESOLVED").sum()),
            unresolved_rows=("reference_status", lambda values: (values == "UNRESOLVED").sum()),
        )
    )

    records = []
    for _, row in indb.iterrows():
        recipe_code = normalize_identifier(row.get("food_code"))
        name_row = recipe_names.loc[recipe_code] if recipe_code in recipe_names.index else None
        serving_row = (
            recipe_servings.loc[recipe_code]
            if recipe_code in recipe_servings.index
            else None
        )
        ingredient_row = (
            ingredient_status.loc[recipe_code]
            if recipe_code in ingredient_status.index
            else None
        )

        unresolved = int(ingredient_row["unresolved_rows"]) if ingredient_row is not None else 0
        resolved = int(ingredient_row["resolved_rows"]) if ingredient_row is not None else 0
        if unresolved == 0 and resolved > 0:
            ingredient_status_label = "RESOLVED"
        elif resolved > 0:
            ingredient_status_label = "PARTIAL"
        elif unresolved > 0:
            ingredient_status_label = "UNRESOLVED"
        else:
            ingredient_status_label = "NO_INGREDIENT_ROWS"

        records.append(
            {
                "recipe_code": recipe_code,
                "recipe_name": (
                    name_row.get("recipe_name")
                    if name_row is not None
                    else row.get("food_name")
                ),
                "source_recipe_name": (
                    name_row.get("recipe_name_org")
                    if name_row is not None
                    else None
                ),
                "primarysource": row.get("primarysource"),
                "ingredient_rows": (
                    int(ingredient_row["ingredient_rows"])
                    if ingredient_row is not None
                    else 0
                ),
                "resolved_ingredient_rows": resolved,
                "unresolved_ingredient_rows": unresolved,
                "ingredient_reference_status": ingredient_status_label,
                "recipe_level_nutrition_status": "VALID",
                "allergen_safety_status": (
                    "NOT_ESTABLISHED"
                    if unresolved > 0
                    else "NOT_ESTABLISHED"
                ),
                "no_of_servings": (
                    serving_row.get("no_of_servings")
                    if serving_row is not None
                    else None
                ),
                "size_of_servings": (
                    serving_row.get("size_of_servings")
                    if serving_row is not None
                    else None
                ),
                "servings_unit": (
                    serving_row.get("servings_unit")
                    if serving_row is not None
                    else row.get("servings_unit")
                ),
                "energy_kcal": row.get("energy_kcal"),
                "carb_g": row.get("carb_g"),
                "protein_g": row.get("protein_g"),
                "fat_g": row.get("fat_g"),
                "freesugar_g": row.get("freesugar_g"),
                "fibre_g": row.get("fibre_g"),
                "sfa_mg": row.get("sfa_mg"),
                "sodium_mg": row.get("sodium_mg"),
                "potassium_mg": row.get("potassium_mg"),
                "phosphorus_mg": row.get("phosphorus_mg"),
                "calcium_mg": row.get("calcium_mg"),
                "iron_mg": row.get("iron_mg"),
                "cholesterol_mg": row.get("cholesterol_mg"),
                "energy_kcal_per_serving": row.get(
                    "unit_serving_energy_kcal"
                ),
                "carbohydrate_g_per_serving": row.get(
                    "unit_serving_carb_g"
                ),
                "protein_g_per_serving": row.get(
                    "unit_serving_protein_g"
                ),
                "fat_g_per_serving": row.get(
                    "unit_serving_fat_g"
                ),
                "free_sugar_g_per_serving": row.get(
                    "unit_serving_freesugar_g"
                ),
                "fiber_g_per_serving": row.get(
                    "unit_serving_fibre_g"
                ),
                "saturated_fat_g_per_serving": (
                    row.get("unit_serving_sfa_mg") / 1000.0
                    if pd.notna(row.get("unit_serving_sfa_mg"))
                    else None
                ),
                "sodium_mg_per_serving": row.get(
                    "unit_serving_sodium_mg"
                ),
                "potassium_mg_per_serving": row.get(
                    "unit_serving_potassium_mg"
                ),
                "phosphorus_mg_per_serving": row.get(
                    "unit_serving_phosphorus_mg"
                ),
                "calcium_mg_per_serving": row.get(
                    "unit_serving_calcium_mg"
                ),
                "iron_mg_per_serving": row.get(
                    "unit_serving_iron_mg"
                ),
                "cholesterol_mg_per_serving": row.get(
                    "unit_serving_cholesterol_mg"
                ),
                "source_file": "INDB.xlsx",
                "source_sheet": "Nutrient Data",
                "source_sha256": sha256_file(find_file("INDB.xlsx")),
            }
        )
    return pd.DataFrame(records)


def main():
    indb = read_excel("INDB.xlsx", "Nutrient Data")
    recipes = read_excel("recipes.xlsx", "Sheet1")
    names = read_excel("recipes_names.xlsx", "sheet1")
    servings = read_excel("recipes_servingsize.xlsx", "Sheet1")
    us_fct = read_excel("US_fct.xlsx", "Sheet1")
    uk_fct = read_excel("UK_fct.xlsx", "Sheet1")

    source_lookup = {}
    source_lookup.update(source_mapping(us_fct, "US_fct"))
    source_lookup.update(source_mapping(uk_fct, "UK_fct"))

    classification = []
    for _, row in recipes.iterrows():
        status, source = classify_ingredient(row, source_lookup)
        classification.append(
            {
                **row.to_dict(),
                "reference_status": status,
                "source_name": source.get("source_name"),
                "source_food_code": source.get("source_food_code"),
                "source_food_code_org": source.get("source_food_code_org"),
                "source_food_name": source.get("source_food_name"),
                "source_primary_reference": source.get(
                    "source_primary_reference"
                ),
            }
        )
    classified = pd.DataFrame(classification)

    resolved = classified[classified["reference_status"] == "RESOLVED"].copy()
    unresolved = classified[classified["reference_status"] == "UNRESOLVED"].copy()
    recipe_records = build_recipe_records(indb, names, servings, classified)

    resolved_path = PROCESSED_DIR / "indb_resolved_records.csv"
    unresolved_path = PROCESSED_DIR / "indb_unresolved_records.csv"
    recipe_path = PROCESSED_DIR / "indb_recipe_records.csv"
    resolved.to_csv(resolved_path, index=False, encoding="utf-8-sig")
    unresolved.to_csv(unresolved_path, index=False, encoding="utf-8-sig")
    recipe_records.to_csv(recipe_path, index=False, encoding="utf-8-sig")

    source_files = [
        "INDB.xlsx",
        "recipes.xlsx",
        "recipes_names.xlsx",
        "recipes_servingsize.xlsx",
        "US_fct.xlsx",
        "UK_fct.xlsx",
    ]
    source_integrity = {
        filename: {
            "path": str(find_file(filename).relative_to(ROOT)),
            "sha256": sha256_file(find_file(filename)),
        }
        for filename in source_files
    }

    audit = {
        "project": "NutriCare AI",
        "step": "INDB Reference Audit",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "original_ingredient_rows": len(recipes),
        "resolved_ingredient_rows": len(resolved),
        "unresolved_ingredient_rows": len(unresolved),
        "original_recipe_records": len(indb),
        "usable_recipe_records": len(recipe_records),
        "resolved_unique_ingredient_codes": int(
            resolved["food_code"].dropna().nunique()
        ),
        "unresolved_unique_ingredient_codes": int(
            unresolved["food_code"].dropna().nunique()
        ),
        "source_integrity": source_integrity,
        "recipe_nutrition_status": (
            "INDEPENDENTLY_USABLE_WHERE_REQUIRED_COLUMNS_EXIST"
        ),
        "allergen_safety": "NOT_ESTABLISHED",
        "status": "PARTIAL_RESOLUTION",
    }
    report = {
        "project": "NutriCare AI",
        "step": "INDB Reference Resolution",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "resolved_records": str(resolved_path.relative_to(ROOT)),
        "unresolved_records": str(unresolved_path.relative_to(ROOT)),
        "recipe_records": str(recipe_path.relative_to(ROOT)),
        "resolution_status": "PARTIAL",
        "unresolved_records_quarantined": True,
        "recipe_level_nutrition_preserved": True,
        "allergen_safety": "NOT_ESTABLISHED",
        "source_files_modified": False,
    }

    (REPORT_DIR / "indb_reference_audit.json").write_text(
        json.dumps(audit, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )
    (REPORT_DIR / "indb_reference_resolution_report.json").write_text(
        json.dumps(report, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )
    print(
        f"INDB resolved: {len(resolved)}; "
        f"quarantined: {len(unresolved)}; "
        f"recipe records: {len(recipe_records)}"
    )


if __name__ == "__main__":
    main()
