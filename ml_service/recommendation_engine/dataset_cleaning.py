import hashlib
import json
import re

from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
INDB_DIR = DATA_DIR / "nutrition" / "INDB" / "extracted"
FOUNDATION_DIR = (
    DATA_DIR / "nutrition" / "USDA" / "Foundation" / "extracted"
)
LEGACY_DIR = (
    DATA_DIR / "nutrition" / "USDA" / "SR_Legacy" / "extracted"
)
MEDLINE_FILE = (
    DATA_DIR / "disease_knowledge" / "MedlinePlus"
    / "extracted" / "mplus_topics_2026-12-16.xml"
)
OUTPUT_DIR = DATA_DIR / "processed" / "recommendation"
REPORT_DIR = ROOT / "reports" / "recommendation"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)


def find_file(folder, filename):
    matches = list(folder.rglob(filename))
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
        return None
    return re.sub(r"\s+", "", str(value).strip()).upper()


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


def clean_indb():
    indb = pd.read_excel(
        find_file(INDB_DIR, "INDB.xlsx"),
        sheet_name="Nutrient Data",
        engine="openpyxl",
    )
    indb["food_code"] = indb["food_code"].map(normalize_identifier)
    indb["normalized_food_name"] = indb["food_name"].map(normalize_name)
    indb["duplicate_food_code"] = indb["food_code"].duplicated(keep=False)
    indb["source_file"] = "INDB.xlsx"
    indb["source_sheet"] = "Nutrient Data"
    path = write_csv(indb, "cleaned_indb_nutrient.csv")
    return indb, path


def clean_recipes():
    recipes = pd.read_excel(
        find_file(INDB_DIR, "recipes.xlsx"),
        sheet_name="Sheet1",
        engine="openpyxl",
    )
    recipes["recipe_code"] = recipes["recipe_code"].map(normalize_identifier)
    recipes["food_code"] = recipes["food_code"].map(normalize_identifier)
    recipes["food_code_org"] = recipes["food_code_org"].map(
        normalize_identifier
    )
    recipes["normalized_recipe_name"] = recipes["recipe_name"].map(
        normalize_name
    )
    recipes["normalized_ingredient_name"] = recipes[
        "ingredient_name_org"
    ].map(normalize_name)
    recipes["source_file"] = "recipes.xlsx"
    path = write_csv(recipes, "cleaned_indb_recipes.csv")
    return recipes, path


def clean_servings():
    servings = pd.read_excel(
        find_file(INDB_DIR, "recipes_servingsize.xlsx"),
        sheet_name="Sheet1",
        engine="openpyxl",
    )
    servings["recipe_code"] = servings["recipe_code"].map(
        normalize_identifier
    )
    servings["normalized_recipe_name"] = servings["recipe_name"].map(
        normalize_name
    )
    servings["source_file"] = "recipes_servingsize.xlsx"
    path = write_csv(servings, "cleaned_indb_servings.csv")
    return servings, path


def clean_usda(folder, dataset_name):
    food = pd.read_csv(
        find_file(folder, "food.csv"),
        low_memory=False,
    )
    nutrient = pd.read_csv(
        find_file(folder, "nutrient.csv"),
        low_memory=False,
    )
    food_nutrient = pd.read_csv(
        find_file(folder, "food_nutrient.csv"),
        low_memory=False,
    )
    food_portion = pd.read_csv(
        find_file(folder, "food_portion.csv"),
        low_memory=False,
    )

    food["normalized_food_name"] = food["description"].map(normalize_name)
    food["duplicate_fdc_id"] = food["fdc_id"].duplicated(keep=False)
    food["source_dataset"] = dataset_name
    food_nutrient["source_dataset"] = dataset_name
    food_nutrient["nutrient_metadata_present"] = (
        food_nutrient["nutrient_id"].isin(nutrient["id"])
    )
    food_nutrient["food_reference_present"] = (
        food_nutrient["fdc_id"].isin(food["fdc_id"])
    )
    food_portion["source_dataset"] = dataset_name

    suffix = (
        "foundation"
        if dataset_name == "USDA_Foundation"
        else "sr_legacy"
    )
    food_path = write_csv(
        food,
        f"cleaned_usda_{suffix}_food.csv",
    )
    nutrient_path = write_csv(
        nutrient,
        f"cleaned_usda_{suffix}_nutrient.csv",
    )
    nutrient_records_path = write_csv(
        food_nutrient,
        f"cleaned_usda_{suffix}_nutrient_records.csv",
    )
    portion_path = write_csv(
        food_portion,
        f"cleaned_usda_{suffix}_portions.csv",
    )
    return {
        "food": food,
        "nutrient": nutrient,
        "food_nutrient": food_nutrient,
        "food_portion": food_portion,
        "paths": {
            "food": str(food_path.relative_to(ROOT)),
            "nutrient": str(nutrient_path.relative_to(ROOT)),
            "nutrient_records": str(
                nutrient_records_path.relative_to(ROOT)
            ),
            "portions": str(portion_path.relative_to(ROOT)),
        },
    }


def clean_medlineplus():
    xml_text = MEDLINE_FILE.read_bytes().decode("utf-8-sig").lstrip()
    root = ElementTree.fromstring(xml_text)
    records = []
    for element in root.iter():
        if element.tag.split("}")[-1] != "health-topic":
            continue
        if element.get("language") != "English":
            continue
        records.append(
            {
                "topic_id": element.get("id"),
                "title": element.get("title"),
                "normalized_title": normalize_name(element.get("title")),
                "url": element.get("url"),
                "date_created": element.get("date-created"),
                "meta_description": element.get("meta-desc"),
                "language": element.get("language"),
            }
        )
    topics = pd.DataFrame(records)
    path = write_csv(topics, "cleaned_medlineplus_topics.csv")
    return topics, path


def main():
    indb, indb_path = clean_indb()
    recipes, recipes_path = clean_recipes()
    servings, servings_path = clean_servings()
    foundation = clean_usda(
        FOUNDATION_DIR,
        "USDA_Foundation",
    )
    legacy = clean_usda(
        LEGACY_DIR,
        "USDA_SR_Legacy",
    )
    topics, topics_path = clean_medlineplus()

    report = {
        "project": "NutriCare AI",
        "step": "Dataset Cleaning",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "outputs": {
            "indb_nutrient": str(indb_path.relative_to(ROOT)),
            "indb_recipes": str(recipes_path.relative_to(ROOT)),
            "indb_servings": str(servings_path.relative_to(ROOT)),
            "foundation": foundation["paths"],
            "legacy": legacy["paths"],
            "medlineplus_topics": str(topics_path.relative_to(ROOT)),
        },
        "counts": {
            "indb_nutrient_records": len(indb),
            "indb_recipe_rows": len(recipes),
            "indb_serving_records": len(servings),
            "foundation_food_records": len(foundation["food"]),
            "foundation_nutrient_records": len(
                foundation["food_nutrient"]
            ),
            "legacy_food_records": len(legacy["food"]),
            "legacy_nutrient_records": len(legacy["food_nutrient"]),
            "english_medlineplus_topics": len(topics),
        },
        "data_quality": {
            "indb_duplicate_food_codes": int(
                indb["duplicate_food_code"].sum()
            ),
            "foundation_duplicate_fdc_ids": int(
                foundation["food"]["duplicate_fdc_id"].sum()
            ),
            "foundation_unresolved_nutrient_ids": int(
                (~foundation["food_nutrient"][
                    "nutrient_metadata_present"
                ]).sum()
            ),
            "legacy_unresolved_nutrient_ids": int(
                (~legacy["food_nutrient"][
                    "nutrient_metadata_present"
                ]).sum()
            ),
        },
        "source_files_modified": False,
        "status": "CLEANING_COMPLETE_WITH_QUARANTINE_REQUIRED",
    }
    (REPORT_DIR / "dataset_cleaning_report.json").write_text(
        json.dumps(report, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )
    print(
        "Dataset cleaning complete; "
        f"INDB recipes: {len(recipes)}, "
        f"Foundation foods: {len(foundation['food'])}, "
        f"Legacy foods: {len(legacy['food'])}"
    )


if __name__ == "__main__":
    main()
