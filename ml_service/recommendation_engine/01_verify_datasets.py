
import json
import hashlib
import pandas as pd
import xml.etree.ElementTree as ET

from pathlib import Path
from datetime import datetime, timezone
from pandas.api.types import is_numeric_dtype

ROOT = Path(__file__).resolve().parents[1]
NUTRITION = ROOT / "data" / "nutrition"
REPORT_DIR = ROOT / "reports" / "recommendation"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

report = {
    "project": "NutriCare AI",
    "step": "Dataset Verification",
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "datasets": {},
    "errors": [],
    "clinical_validation": False
}


def sha256_file(path):
    digest = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1048576), b""):
            digest.update(chunk)

    return digest.hexdigest()


def find_file(folder, filename):
    matches = list(folder.rglob(filename))

    if len(matches) != 1:
        raise ValueError(
            f"Expected one {filename}, found {len(matches)}"
        )

    return matches[0]


def inspect_dataframe(df):
    return {
        "rows": len(df),
        "columns_count": len(df.columns),
        "columns": df.columns.astype(str).tolist(),
        "dtypes": {
            str(k): str(v)
            for k, v in df.dtypes.items()
        },
        "missing_values": {
            str(k): int(v)
            for k, v in df.isna().sum().items()
        },
        "exact_duplicate_rows": int(df.duplicated().sum())
    }


def require_columns(df, required, label):
    missing = [
        column for column in required
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            f"{label}: missing required columns: {missing}"
        )


def require_numeric_columns(df, required, label):
    invalid = [
        column for column in required
        if column in df.columns and not is_numeric_dtype(df[column])
    ]

    if invalid:
        raise ValueError(
            f"{label}: non-numeric columns: {invalid}"
        )


def require_unique_identifier(df, column, label):
    if column not in df.columns:
        raise ValueError(
            f"{label}: missing identifier column: {column}"
        )

    if df[column].isna().any():
        raise ValueError(
            f"{label}: missing identifier values in {column}"
        )

    duplicates = int(df[column].duplicated().sum())

    if duplicates:
        raise ValueError(
            f"{label}: duplicate identifier values in {column}: "
            f"{duplicates}"
        )


def require_references(
    child,
    child_column,
    parent,
    parent_column,
    label
):
    parent_values = set(parent[parent_column].dropna())
    child_values = set(child[child_column].dropna())
    missing = child_values - parent_values

    if missing:
        raise ValueError(
            f"{label}: {len(missing)} unresolved {child_column} values"
        )


def audit_references(
    child,
    child_column,
    parent,
    parent_column,
):
    parent_values = set(parent[parent_column].dropna())
    child_values = set(child[child_column].dropna())
    missing = child_values - parent_values
    return {
        "status": "PASS" if not missing else "REVIEW_REQUIRED",
        "unresolved_unique_values": len(missing),
        "unresolved_values": sorted(str(value) for value in missing)[:50],
    }


def inspect_excel(path):
    result = {
        "path": str(path.relative_to(ROOT)),
        "sha256": sha256_file(path),
        "sheets": {}
    }

    with pd.ExcelFile(path, engine="openpyxl") as workbook:
        for sheet in workbook.sheet_names:
            df = pd.read_excel(
                path,
                sheet_name=sheet,
                engine="openpyxl"
            )

            result["sheets"][sheet] = inspect_dataframe(df)

            print(f"  Sheet: {sheet}")
            print(f"  Rows: {len(df):,}")
            print(f"  Columns: {len(df.columns)}")
            print(f"  Names: {df.columns.tolist()}")

    return result


def inspect_csv(path):
    df = pd.read_csv(path, low_memory=False)

    result = inspect_dataframe(df)
    result["path"] = str(path.relative_to(ROOT))
    result["sha256"] = sha256_file(path)

    print(f"  Rows: {len(df):,}")
    print(f"  Columns: {len(df.columns)}")
    print(f"  Names: {df.columns.tolist()}")

    return result


def verify_indb():
    print("\n" + "=" * 65)
    print("DATASET 1: INDIAN NUTRIENT DATABANK")
    print("=" * 65)

    folder = NUTRITION / "INDB" / "extracted"

    required_files = [
        "INDB.xlsx",
        "recipes.xlsx",
        "recipes_names.xlsx",
        "recipes_servingsize.xlsx",
        "Units.xlsx",
        "US_fct.xlsx",
        "UK_fct.xlsx"
    ]

    result = {}

    for filename in required_files:
        print(f"\nFile: {filename}")

        path = find_file(folder, filename)
        result[filename] = inspect_excel(path)

    indb = pd.read_excel(
        find_file(folder, "INDB.xlsx"),
        sheet_name="Nutrient Data",
        engine="openpyxl"
    )
    require_columns(
        indb,
        [
            "food_code",
            "food_name",
            "energy_kcal",
            "carb_g",
            "protein_g",
            "fat_g",
            "freesugar_g",
            "fibre_g",
            "sfa_mg",
            "servings_unit"
        ],
        "INDB Nutrient Data"
    )
    require_numeric_columns(
        indb,
        [
            "energy_kcal",
            "carb_g",
            "protein_g",
            "fat_g",
            "freesugar_g",
            "fibre_g",
            "sfa_mg"
        ],
        "INDB Nutrient Data"
    )
    require_unique_identifier(
        indb,
        "food_code",
        "INDB Nutrient Data"
    )

    recipes = pd.read_excel(
        find_file(folder, "recipes.xlsx"),
        sheet_name="Sheet1",
        engine="openpyxl"
    )
    require_columns(
        recipes,
        [
            "recipe_code",
            "recipe_name",
            "ingredient_name_org",
            "food_code",
            "food_name",
            "amount",
            "unit"
        ],
        "INDB recipes"
    )
    ingredient_reference_audit = audit_references(
        recipes,
        "food_code",
        indb,
        "food_code",
    )

    names = pd.read_excel(
        find_file(folder, "recipes_names.xlsx"),
        sheet_name="sheet1",
        engine="openpyxl"
    )
    require_columns(
        names,
        ["recipe_code", "recipe_name", "primarysource"],
        "INDB recipe names"
    )
    require_unique_identifier(
        names,
        "recipe_code",
        "INDB recipe names"
    )

    servings = pd.read_excel(
        find_file(folder, "recipes_servingsize.xlsx"),
        sheet_name="Sheet1",
        engine="openpyxl"
    )
    require_columns(
        servings,
        [
            "recipe_code",
            "recipe_name",
            "no_of_servings",
            "size_of_servings",
            "servings_unit"
        ],
        "INDB recipe servings"
    )
    serving_reference_audit = audit_references(
        servings,
        "recipe_code",
        names,
        "recipe_code",
    )

    result["validation"] = {
        "required_columns": "PASS",
        "numeric_nutrients": "PASS",
        "unique_identifiers": "PASS",
        "referential_integrity": (
            "PASS"
            if ingredient_reference_audit["status"] == "PASS"
            and serving_reference_audit["status"] == "PASS"
            else "REVIEW_REQUIRED"
        )
    }
    result["reference_audit"] = {
        "recipe_ingredient": ingredient_reference_audit,
        "recipe_serving": serving_reference_audit,
    }
    result["source_integrity"] = (
        "PASS"
        if ingredient_reference_audit["status"] == "PASS"
        else "REVIEW_REQUIRED"
    )

    return result


def verify_usda(dataset_name, folder):
    print("\n" + "=" * 65)
    print(dataset_name)
    print("=" * 65)

    required_files = [
        "food.csv",
        "food_nutrient.csv",
        "nutrient.csv",
        "food_portion.csv",
        "food_category.csv",
        "measure_unit.csv"
    ]

    result = {}

    for filename in required_files:
        print(f"\nFile: {filename}")

        path = find_file(folder, filename)
        result[filename] = inspect_csv(path)

    tables = {
        filename: pd.read_csv(
            find_file(folder, filename),
            low_memory=False
        )
        for filename in required_files
    }

    required_columns = {
        "food.csv": ["fdc_id", "data_type", "description"],
        "food_nutrient.csv": [
            "id",
            "fdc_id",
            "nutrient_id",
            "amount"
        ],
        "nutrient.csv": ["id", "name", "unit_name"],
        "food_portion.csv": [
            "id",
            "fdc_id",
            "amount",
            "measure_unit_id",
            "gram_weight"
        ],
        "food_category.csv": ["id", "code", "description"],
        "measure_unit.csv": ["id", "name"]
    }

    for filename, columns in required_columns.items():
        require_columns(
            tables[filename],
            columns,
            f"{dataset_name} {filename}"
        )

    require_unique_identifier(
        tables["food.csv"],
        "fdc_id",
        f"{dataset_name} food"
    )
    require_unique_identifier(
        tables["nutrient.csv"],
        "id",
        f"{dataset_name} nutrient"
    )
    require_unique_identifier(
        tables["food_category.csv"],
        "id",
        f"{dataset_name} food category"
    )
    require_unique_identifier(
        tables["measure_unit.csv"],
        "id",
        f"{dataset_name} measure unit"
    )

    food_reference_audit = audit_references(
        tables["food_nutrient.csv"],
        "fdc_id",
        tables["food.csv"],
        "fdc_id",
    )
    nutrient_reference_audit = audit_references(
        tables["food_nutrient.csv"],
        "nutrient_id",
        tables["nutrient.csv"],
        "id",
    )
    portion_food_reference_audit = audit_references(
        tables["food_portion.csv"],
        "fdc_id",
        tables["food.csv"],
        "fdc_id",
    )
    portion_unit_reference_audit = audit_references(
        tables["food_portion.csv"],
        "measure_unit_id",
        tables["measure_unit.csv"],
        "id",
    )

    require_numeric_columns(
        tables["food_nutrient.csv"],
        ["amount"],
        f"{dataset_name} food nutrient"
    )
    require_numeric_columns(
        tables["food_portion.csv"],
        ["amount", "gram_weight"],
        f"{dataset_name} food portion"
    )

    result["validation"] = {
        "required_columns": "PASS",
        "numeric_values": "PASS",
        "unique_identifiers": "PASS",
        "referential_integrity": (
            "PASS"
            if all(
                audit["status"] == "PASS"
                for audit in [
                    food_reference_audit,
                    nutrient_reference_audit,
                    portion_food_reference_audit,
                    portion_unit_reference_audit,
                ]
            )
            else "REVIEW_REQUIRED"
        )
    }
    result["reference_audit"] = {
        "food_nutrient_to_food": food_reference_audit,
        "food_nutrient_to_nutrient": nutrient_reference_audit,
        "food_portion_to_food": portion_food_reference_audit,
        "food_portion_to_measure_unit": portion_unit_reference_audit,
    }
    result["source_integrity"] = (
        "PASS"
        if nutrient_reference_audit["status"] == "PASS"
        else "REVIEW_REQUIRED"
    )

    return result


def verify_medlineplus():
    print("\n" + "=" * 65)
    print("DATASET 4: MEDLINEPLUS")
    print("=" * 65)

    folder = (
        ROOT / "data" / "disease_knowledge"
        / "MedlinePlus" / "extracted"
    )

    path = find_file(folder, "*.xml")

    xml_text = path.read_bytes().decode("utf-8-sig").lstrip()
    root = ET.fromstring(xml_text)

    topics = [
        element for element in root.iter()
        if element.tag.split("}")[-1] == "health-topic"
    ]

    english_topics = [
        topic for topic in topics
        if topic.get("language") == "English"
    ]

    if not topics:
        raise ValueError("No health topics found")

    titles = [
        topic.get("title", "")
        for topic in english_topics
    ]

    print(f"Total health topics: {len(topics):,}")
    print(f"English health topics: {len(english_topics):,}")

    keywords = [
        "diabetes",
        "blood pressure",
        "hypertension",
        "fatty liver",
        "cholesterol",
        "obesity",
        "anemia",
        "thyroid",
        "kidney",
        "heart disease",
        "polycystic ovary",
        "irritable bowel"
    ]

    matches = {}

    for keyword in keywords:
        found = [
            title for title in titles
            if keyword in title.lower()
        ]

        matches[keyword] = found

        print(f"\n{keyword}: {len(found)} matching topics")

        for title in found[:5]:
            print(f"  - {title}")

    return {
        "path": str(path.relative_to(ROOT)),
        "sha256": sha256_file(path),
        "total_topics": len(topics),
        "english_topics": len(english_topics),
        "keyword_matches": matches
    }


def verify_existing_nutrition():
    print("\n" + "=" * 65)
    print("EXISTING NUTRITION FILES")
    print("=" * 65)

    filenames = [
        "food_catalogue.csv",
        "unique_dish_catalogue.csv",
        "nutrition_import.csv",
        "nutrition_import_staging.csv",
        "verified_food_nutrition.csv",
        "nutrition_allergen_review.csv",
        "nutrition_source_register.csv"
    ]

    result = {}

    for filename in filenames:
        path = NUTRITION / filename

        if not path.exists():
            result[filename] = {"status": "NOT_FOUND"}
            continue

        print(f"\nFile: {filename}")
        result[filename] = inspect_csv(path)

    return result


def compare_indb_versions():
    print("\n" + "=" * 65)
    print("INDB VERSION COMPARISON")
    print("=" * 65)

    paths = list(NUTRITION.rglob("INDB.xlsx"))

    results = []

    for path in paths:
        digest = sha256_file(path)

        results.append({
            "path": str(path.relative_to(ROOT)),
            "sha256": digest
        })

        print(path)
        print(f"SHA256: {digest}")

    identical = (
        len(results) > 1
        and len({item["sha256"] for item in results}) == 1
    )

    print(f"All INDB.xlsx copies identical: {identical}")

    return {
        "copies": results,
        "all_copies_identical": identical
    }


def inspect_source_file(path):
    return {
        "path": str(path.relative_to(ROOT)),
        "sha256": sha256_file(path),
        "size_bytes": path.stat().st_size
    }


def verify_source_provenance():
    indb_folder = NUTRITION / "INDB" / "extracted"
    foundation_folder = (
        NUTRITION / "USDA" / "Foundation" / "extracted"
    )
    legacy_folder = (
        NUTRITION / "USDA" / "SR_Legacy" / "extracted"
    )
    medline_folder = (
        ROOT / "data" / "disease_knowledge"
        / "MedlinePlus" / "extracted"
    )

    return {
        "INDB": {
            "documentation": [
                inspect_source_file(find_file(indb_folder, "README.md")),
                inspect_source_file(find_file(indb_folder, "INDB.do"))
            ],
            "license_status": "NOT_FOUND_IN_PROVIDED_FILES",
            "review_required": True
        },
        "USDA_Foundation": {
            "documentation": [
                inspect_source_file(
                    find_file(
                        foundation_folder,
                        "*Field*Descriptions*.xlsx"
                    )
                )
            ],
            "license_status": "NOT_FOUND_IN_PROVIDED_FILES",
            "review_required": True
        },
        "USDA_SR_Legacy": {
            "documentation": [
                inspect_source_file(
                    find_file(
                        legacy_folder,
                        "*Field*Descriptions*.xlsx"
                    )
                )
            ],
            "license_status": "NOT_FOUND_IN_PROVIDED_FILES",
            "review_required": True
        },
        "MedlinePlus": {
            "documentation": [
                inspect_source_file(find_file(medline_folder, "*.xml"))
            ],
            "license_status": "NOT_FOUND_IN_PROVIDED_FILES",
            "review_required": True
        }
    }


tasks = {
    "INDB": verify_indb,

    "USDA_Foundation": lambda: verify_usda(
        "DATASET 2: USDA FOUNDATION",
        NUTRITION / "USDA" / "Foundation" / "extracted"
    ),

    "USDA_SR_Legacy": lambda: verify_usda(
        "DATASET 3: USDA SR LEGACY",
        NUTRITION / "USDA" / "SR_Legacy" / "extracted"
    ),

    "MedlinePlus": verify_medlineplus,

    "Existing_Nutrition": verify_existing_nutrition,

    "INDB_Version_Comparison": compare_indb_versions
}

report["source_provenance"] = verify_source_provenance()

for name, function in tasks.items():
    try:
        details = function()
        source_integrity = details.get(
            "source_integrity",
            "PASS",
        )
        report["datasets"][name] = {
            "status": (
                "PASS"
                if source_integrity == "PASS"
                else "REVIEW_REQUIRED"
            ),
            "details": details
        }

    except Exception as error:
        report["datasets"][name] = {
            "status": "FAILED"
        }

        report["errors"].append({
            "dataset": name,
            "error": str(error)
        })

        print(f"\nERROR: {name}: {error}")


passed = sum(
    item["status"] == "PASS"
    for item in report["datasets"].values()
)

report["summary"] = {
    "total_checks": len(tasks),
    "passed": passed,
    "failed": sum(
        item["status"] == "FAILED"
        for item in report["datasets"].values()
    ),
    "review_required": sum(
        item["status"] == "REVIEW_REQUIRED"
        for item in report["datasets"].values()
    ),
    "status": (
        "STRUCTURE_VERIFICATION_PASS"
        if passed == len(tasks)
        else "REVIEW_REQUIRED"
    ),
    "license_review_required": True,
    "clinical_validation": "NOT_PERFORMED"
}

output = REPORT_DIR / "01_dataset_verification.json"

with output.open("w", encoding="utf-8") as file:
    json.dump(
        report,
        file,
        indent=4,
        ensure_ascii=False
    )

print("\n" + "=" * 65)
print("FINAL DATASET VERIFICATION SUMMARY")
print("=" * 65)

for name, result in report["datasets"].items():
    print(f"{name}: {result['status']}")

print(f"\nPassed: {passed}/{len(tasks)}")
print(f"Status: {report['summary']['status']}")
print(f"Report saved: {output}")
print("Clinical validation: NOT PERFORMED")
print("Existing models: NOT MODIFIED")
print("Source datasets: NOT MODIFIED")

if report["errors"]:
    raise SystemExit(1)
