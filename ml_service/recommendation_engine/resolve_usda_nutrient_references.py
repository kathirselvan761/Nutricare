import hashlib
import json

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
FOUNDATION_DIR = (
    ROOT / "data" / "nutrition" / "USDA"
    / "Foundation" / "extracted"
)
PROCESSED_DIR = ROOT / "data" / "processed" / "recommendation"
REPORT_DIR = ROOT / "reports" / "recommendation"
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)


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


def read_csv(filename):
    return pd.read_csv(find_file(filename), low_memory=False)


def write_csv(dataframe, path):
    temporary = path.with_suffix(".tmp")
    dataframe.to_csv(
        temporary,
        index=False,
        encoding="utf-8-sig",
    )
    temporary.replace(path)


def main():
    food = read_csv("food.csv")
    food_nutrient = read_csv("food_nutrient.csv")
    nutrient = read_csv("nutrient.csv")

    nutrient_ids = set(nutrient["id"].dropna())
    unresolved_mask = ~food_nutrient["nutrient_id"].isin(nutrient_ids)
    unresolved = food_nutrient[unresolved_mask].copy()
    valid = food_nutrient[~unresolved_mask].copy()

    food_lookup = food.set_index("fdc_id")
    unresolved["food_name"] = unresolved["fdc_id"].map(
        food_lookup["description"]
    )
    unresolved["data_type"] = unresolved["fdc_id"].map(
        food_lookup["data_type"]
    )
    unresolved["quarantine_reason"] = (
        "nutrient_id_missing_from_nutrient_metadata"
    )
    unresolved["measurement_usable"] = False

    valid = valid.merge(
        nutrient,
        left_on="nutrient_id",
        right_on="id",
        how="left",
        suffixes=("", "_metadata"),
    )
    valid = valid.merge(
        food[["fdc_id", "description", "data_type"]],
        on="fdc_id",
        how="left",
    )
    valid = valid.rename(
        columns={
            "description": "food_name",
            "name": "nutrient_name",
            "unit_name": "nutrient_unit",
        }
    )
    valid["measurement_usable"] = valid["amount"].notna()

    unresolved_path = PROCESSED_DIR / "usda_unresolved_nutrients.csv"
    valid_path = PROCESSED_DIR / "usda_valid_nutrient_records.csv"
    foundation_food_path = (
        PROCESSED_DIR / "usda_foundation_food_records.csv"
    )
    supporting_food_path = (
        PROCESSED_DIR / "usda_supporting_food_records.csv"
    )
    foundation_nutrient_path = (
        PROCESSED_DIR / "usda_foundation_nutrient_records.csv"
    )
    write_csv(unresolved, unresolved_path)
    write_csv(valid, valid_path)

    foundation_food = food[food["data_type"] == "foundation_food"].copy()
    supporting_food = food[food["data_type"] != "foundation_food"].copy()
    foundation_ids = set(foundation_food["fdc_id"])
    foundation_nutrients = valid[
        valid["fdc_id"].isin(foundation_ids)
    ].copy()

    write_csv(foundation_food, foundation_food_path)
    write_csv(supporting_food, supporting_food_path)
    write_csv(foundation_nutrients, foundation_nutrient_path)

    unresolved_ids = sorted(
        int(value)
        for value in unresolved["nutrient_id"].dropna().unique()
    )
    unresolved_id_details = []
    for nutrient_id in unresolved_ids:
        rows = unresolved[unresolved["nutrient_id"] == nutrient_id]
        unresolved_id_details.append(
            {
                "nutrient_id": nutrient_id,
                "record_count": len(rows),
                "non_null_amount_count": int(rows["amount"].notna().sum()),
                "food_types": sorted(
                    str(value)
                    for value in rows["data_type"].dropna().unique()
                ),
                "metadata_found": False,
                "name": None,
                "unit": None,
                "resolution_status": "UNRESOLVED",
            }
        )

    source_files = ["food.csv", "food_nutrient.csv", "nutrient.csv"]
    source_integrity = {
        filename: {
            "path": str(find_file(filename).relative_to(ROOT)),
            "sha256": sha256_file(find_file(filename)),
        }
        for filename in source_files
    }

    audit = {
        "project": "NutriCare AI",
        "step": "USDA Foundation Nutrient Reference Audit",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "original_food_nutrient_records": len(food_nutrient),
        "valid_nutrient_records": len(valid),
        "unresolved_nutrient_records": len(unresolved),
        "foundation_food_records": len(foundation_food),
        "supporting_food_records": len(supporting_food),
        "foundation_valid_nutrient_records": len(foundation_nutrients),
        "unresolved_nutrient_ids": unresolved_id_details,
        "source_integrity": source_integrity,
        "supporting_documentation_searched": [
            "Download API Field Descriptions.xlsx",
            "nutrient.csv",
        ],
        "official_metadata_resolution": "NOT_FOUND_IN_PROVIDED_FILES",
        "resolution_status": "QUARANTINED",
        "calculation_eligibility": "EXCLUDE_UNRESOLVED_MEASUREMENTS",
        "source_files_modified": False,
    }
    report = {
        "project": "NutriCare AI",
        "step": "USDA Foundation Nutrient Reference Resolution",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "valid_records": str(valid_path.relative_to(ROOT)),
        "unresolved_records": str(unresolved_path.relative_to(ROOT)),
        "foundation_food_records": str(
            foundation_food_path.relative_to(ROOT)
        ),
        "supporting_food_records": str(
            supporting_food_path.relative_to(ROOT)
        ),
        "foundation_nutrient_records": str(
            foundation_nutrient_path.relative_to(ROOT)
        ),
        "resolution_status": "PARTIAL",
        "unresolved_records_quarantined": True,
        "valid_records_preserved": True,
        "nutrient_name_or_unit_inferred": False,
        "source_integrity_complete": False,
        "source_files_modified": False,
    }

    (REPORT_DIR / "usda_nutrient_reference_audit.json").write_text(
        json.dumps(audit, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )
    (REPORT_DIR / "usda_reference_resolution_report.json").write_text(
        json.dumps(report, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )
    print(
        f"USDA valid records: {len(valid)}; "
        f"quarantined: {len(unresolved)}"
    )


if __name__ == "__main__":
    main()
