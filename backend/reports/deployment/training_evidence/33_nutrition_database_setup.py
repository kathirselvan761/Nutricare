
from pathlib import Path
from datetime import datetime
import hashlib
import json

import numpy as np
import pandas as pd


# ==========================================================
# NUTRICARE AI
# STEP 33 - NUTRITION DATABASE SETUP
# ==========================================================

BASE = Path(__file__).resolve().parent.parent

INPUT_FILE = (
    BASE / "data" / "ml_ready" / "food_nutrition.csv"
)

NUTRITION_DIR = BASE / "data" / "nutrition"

REPORT_DIR = BASE / "reports" / "nutrition"

CONFIG_DIR = BASE / "config"

NUTRITION_DIR.mkdir(parents=True, exist_ok=True)

REPORT_DIR.mkdir(parents=True, exist_ok=True)

CONFIG_DIR.mkdir(parents=True, exist_ok=True)


# ==========================================================
# 1. CONFIGURATION
# ==========================================================

NUTRIENT_COLUMNS = [
    "calories",
    "protein_g",
    "carbs_g",
    "fat_g",
    "fiber_g",
    "gi_score"
]

REQUIRED_COLUMNS = [
    "food_id",
    "dish_name",
    "cuisine_type",
    "meal_occasion"
] + NUTRIENT_COLUMNS


# Previously identified suspected default pattern

DEFAULT_NUTRITION = {
    "calories": 250.0,
    "protein_g": 8.0,
    "carbs_g": 35.0,
    "fat_g": 8.0,
    "fiber_g": 3.0,
    "gi_score": 55.0
}


# ==========================================================
# 2. HELPER FUNCTIONS
# ==========================================================

def file_hash(path):

    sha = hashlib.sha256()

    with path.open("rb") as file:

        for block in iter(
            lambda: file.read(1024 * 1024),
            b""
        ):

            sha.update(block)

    return sha.hexdigest()


def save_json(path, data):

    path.write_text(
        json.dumps(
            data,
            indent=4,
            ensure_ascii=False,
            allow_nan=False
        ),
        encoding="utf-8"
    )


def normalize_text(value):

    if pd.isna(value):
        return ""

    return " ".join(
        str(value).strip().lower().split()
    )


def create_dish_id(dish_key):

    digest = hashlib.sha256(
        dish_key.encode("utf-8")
    ).hexdigest()[:16]

    return "DISH_" + digest.upper()


# ==========================================================
# 3. LOAD EXISTING FOOD DATASET
# ==========================================================

def load_food_dataset():

    print("\nLOADING FOOD DATASET")

    if not INPUT_FILE.is_file():

        raise FileNotFoundError(
            f"Food dataset not found: {INPUT_FILE}"
        )

    df = pd.read_csv(
        INPUT_FILE,
        dtype={"food_id": "string"}
    )

    if df.empty:

        raise ValueError(
            "Food dataset is empty"
        )

    missing_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    if missing_columns:

        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    print("Dataset:", INPUT_FILE)

    print("Total rows:", len(df))

    print("Total columns:", len(df.columns))

    print("\nAVAILABLE COLUMNS")

    for index, column in enumerate(
        df.columns,
        start=1
    ):

        print(f"{index}. {column}")

    return df


# ==========================================================
# 4. PREPARE FOOD CATALOGUE
# ==========================================================

def prepare_food_catalogue(df):

    print("\nPREPARING FOOD CATALOGUE")

    catalogue = df.copy()

    catalogue["food_id"] = (
        catalogue["food_id"]
        .astype("string")
        .str.strip()
    )

    invalid_ids = (
        catalogue["food_id"].isna()
        | catalogue["food_id"].eq("")
    )

    if invalid_ids.any():

        raise ValueError(
            "Missing or empty food IDs detected"
        )

    if catalogue["food_id"].duplicated().any():

        raise ValueError(
            "Duplicate food IDs detected"
        )

    catalogue["dish_name"] = (
        catalogue["dish_name"]
        .apply(normalize_text)
    )

    catalogue["cuisine_type"] = (
        catalogue["cuisine_type"]
        .apply(normalize_text)
    )

    catalogue["meal_occasion"] = (
        catalogue["meal_occasion"]
        .apply(normalize_text)
    )

    if catalogue["dish_name"].eq("").any():

        raise ValueError(
            "Missing dish names detected"
        )

    # Dish name and cuisine identify a catalogue group.
    # Different recipes still require separate verification.

    catalogue["dish_key"] = (
        catalogue["dish_name"]
        + "|"
        + catalogue["cuisine_type"]
    )

    catalogue["dish_id"] = (
        catalogue["dish_key"]
        .apply(create_dish_id)
    )

    # Preserve existing nutrition values separately.

    for column in NUTRIENT_COLUMNS:

        catalogue[
            f"synthetic_{column}"
        ] = pd.to_numeric(
            catalogue[column],
            errors="coerce"
        )

    catalogue = catalogue.drop(
        columns=NUTRIENT_COLUMNS
    )

    # Source information

    catalogue["is_synthetic"] = True

    catalogue["data_source"] = (
        "NutriRecIndia19M"
    )

    catalogue["nutrition_verified"] = False

    catalogue["verification_status"] = (
        "PENDING"
    )

    catalogue["clinical_use_allowed"] = False

    print("Food records:", len(catalogue))

    print(
        "Unique dish names:",
        catalogue["dish_name"].nunique()
    )

    print(
        "Unique dish groups:",
        catalogue["dish_id"].nunique()
    )

    print("Food catalogue preparation: SUCCESS")

    return catalogue


# ==========================================================
# 5. DETECT SUSPECTED DEFAULT NUTRITION
# ==========================================================

def detect_default_nutrition(catalogue):

    print("\nCHECKING DEFAULT NUTRITION PATTERNS")

    default_mask = np.ones(
        len(catalogue),
        dtype=bool
    )

    for column, expected in DEFAULT_NUTRITION.items():

        actual = catalogue[
            f"synthetic_{column}"
        ].to_numpy(dtype=float)

        default_mask &= np.isclose(
            actual,
            expected,
            atol=1e-6,
            rtol=0,
            equal_nan=False
        )

    catalogue["suspected_default_nutrition"] = (
        default_mask
    )

    default_records = catalogue[
        catalogue["suspected_default_nutrition"]
    ].copy()

    default_count = len(default_records)

    default_percentage = (
        default_count / len(catalogue)
    ) * 100

    default_records.to_csv(
        REPORT_DIR / "suspected_default_foods.csv",
        index=False
    )

    print("Matching food records:", default_count)

    print(
        "Matching unique dishes:",
        default_records["dish_name"].nunique()
    )

    print(
        "Matching percentage:",
        round(default_percentage, 2),
        "%"
    )

    return catalogue


# ==========================================================
# 6. CHECK SYNTHETIC NUTRITION QUALITY
# ==========================================================

def check_nutrition_quality(catalogue):

    print("\nSYNTHETIC NUTRITION QUALITY CHECK")

    quality_rows = []

    invalid_mask = pd.Series(
        False,
        index=catalogue.index
    )

    for column in NUTRIENT_COLUMNS:

        source_column = f"synthetic_{column}"

        values = catalogue[source_column]

        missing_mask = values.isna()

        nonfinite_mask = (
            values.notna()
            & ~np.isfinite(values)
        )

        negative_mask = values.lt(0)

        invalid = (
            missing_mask
            | nonfinite_mask
            | negative_mask
        )

        if column == "gi_score":

            invalid |= values.gt(100)

        invalid_mask |= invalid

        quality_rows.append({

            "nutrient": column,

            "missing_values": int(
                missing_mask.sum()
            ),

            "nonfinite_values": int(
                nonfinite_mask.sum()
            ),

            "negative_values": int(
                negative_mask.sum()
            ),

            "invalid_values": int(
                invalid.sum()
            )
        })

    catalogue["synthetic_nutrition_invalid"] = (
        invalid_mask
    )

    quality_df = pd.DataFrame(quality_rows)

    quality_df.to_csv(
        REPORT_DIR / "nutrition_quality_summary.csv",
        index=False
    )

    print(
        quality_df.to_string(index=False)
    )

    print(
        "\nInvalid synthetic nutrition records:",
        int(invalid_mask.sum())
    )

    return catalogue


# ==========================================================
# 7. CREATE UNIQUE DISH CATALOGUE
# ==========================================================

def create_unique_dish_catalogue(catalogue):

    print("\nCREATING UNIQUE DISH CATALOGUE")

    unique_dishes = (
        catalogue
        .groupby(
            [
                "dish_id",
                "dish_name",
                "cuisine_type"
            ],
            as_index=False
        )
        .agg(

            food_record_count=(
                "food_id",
                "count"
            ),

            meal_occasions=(
                "meal_occasion",
                lambda values: "|".join(
                    sorted(set(values) - {""})
                )
            ),

            suspected_default_records=(
                "suspected_default_nutrition",
                "sum"
            ),

            invalid_nutrition_records=(
                "synthetic_nutrition_invalid",
                "sum"
            )
        )
    )

    unique_dishes["nutrition_verified"] = False

    unique_dishes["verification_status"] = (
        "PENDING"
    )

    unique_dishes["clinical_use_allowed"] = False

    if unique_dishes["dish_id"].duplicated().any():

        raise ValueError(
            "Dish ID collision detected"
        )

    print(
        "Unique dish groups:",
        len(unique_dishes)
    )

    return unique_dishes


# ==========================================================
# 8. CREATE NUTRITION VERIFICATION TEMPLATE
# ==========================================================

def create_verification_template(unique_dishes):

    print("\nCREATING NUTRITION VERIFICATION TEMPLATE")

    template = unique_dishes[
        [
            "dish_id",
            "dish_name",
            "cuisine_type",
            "meal_occasions"
        ]
    ].copy()

    # All actual nutrition fields remain empty.
    # Synthetic values must never be copied here
    # as verified values.

    empty_columns = [

        "recipe_id",
        "recipe_description",
        "ingredients",
        "preparation_method",
        "food_category",

        "serving_size_g",
        "nutrition_basis",

        "calories_kcal",
        "protein_g",
        "carbs_g",
        "fat_g",
        "fiber_g",

        "sugar_g",
        "added_sugar_g",
        "saturated_fat_g",

        "sodium_mg",
        "potassium_mg",
        "phosphorus_mg",
        "calcium_mg",
        "iron_mg",

        "gi_score",

        "diet_type",
        "allergens",
        "contains_gluten",
        "contains_dairy",
        "contains_egg",
        "contains_nuts",
        "contains_soy",
        "contains_seafood",

        "nutrition_source",
        "source_reference",
        "source_food_code",
        "source_version",
        "source_license",
        "source_access_date",

        "verification_method",
        "verified_by",
        "verified_at",

        "doctor_reviewed_by",
        "doctor_reviewed_at",

        "notes"
    ]

    for column in empty_columns:

        template[column] = pd.NA

    template["allergen_status"] = "UNKNOWN"

    template["nutrition_verified"] = False

    template["verification_status"] = "PENDING"

    template["doctor_review_status"] = "PENDING"

    template["clinical_use_allowed"] = False

    template["record_status"] = (
        "AWAITING_VERIFIED_NUTRITION"
    )

    print(
        "Template rows:",
        len(template)
    )

    print(
        "Template columns:",
        len(template.columns)
    )

    return template


# ==========================================================
# 9. CREATE VERIFIED DATABASE SCHEMA
# ==========================================================

def create_database_schema(template):

    print("\nCREATING VERIFIED DATABASE SCHEMA")

    # Empty database.
    # Step 34 will validate actual nutrition records.

    verified_database = template.iloc[0:0].copy()

    schema_path = (
        NUTRITION_DIR
        / "verified_food_nutrition.csv"
    )

    # Never overwrite manually verified records.

    if schema_path.exists():

        existing = pd.read_csv(schema_path)

        if list(existing.columns) != list(template.columns):

            raise ValueError(
                "Existing verified database schema differs. "
                "Manual migration required."
            )

        print(
            "Existing verified database preserved:",
            len(existing),
            "rows"
        )

        print(
            "Existing records have not been validated "
            "by Step 33."
        )

        return False, len(existing)

    verified_database.to_csv(
        schema_path,
        index=False
    )

    print("Verified database created")

    print("Verified database rows: 0")

    return True, 0


# ==========================================================
# 10. SAVE NUTRITION CONFIGURATION
# ==========================================================

def save_nutrition_config():

    config = {

        "project": "NutriCare AI",

        "database_version": "1.0",

        "development_mode": "RESEARCH_PROTOTYPE",

        "synthetic_nutrition_allowed_for_clinical_use": False,

        "require_verified_nutrition": True,

        "require_source_reference": True,

        "require_serving_size": True,

        "require_recipe_identification": True,

        "require_allergen_verification": True,

        "allow_unknown_allergens_for_patient_plan": False,

        "allow_unverified_food_for_patient_plan": False,

        "allow_missing_nutrients_as_zero": False,

        "require_condition_specific_rules": True,

        "require_doctor_approval": True,

        "clinical_deployment_approved": False,

        "allowed_nutrition_basis": [

            "per_100g",

            "per_serving"
        ],

        "candidate_nutrition_sources": [

            "ICMR-NIN Indian Food Composition Tables",

            "USDA FoodData Central",

            "Clinician-reviewed recipe nutrient analysis"
        ],

        "source_values_imported": False,

        "source_values_verified": False,

        "notes": [

            "Candidate sources are not imported yet.",

            "Food composition values require recipe matching.",

            "Glycemic index requires a separate valid source.",

            "Unknown allergens must not be treated as absent.",

            "Food preference probability is not medical suitability.",

            "Doctor approval alone does not establish clinical validity."
        ]
    }

    config_path = (
        CONFIG_DIR / "nutrition_config.json"
    )

    if config_path.exists():

        print(
            "Existing nutrition configuration preserved"
        )

        return

    save_json(config_path, config)

    print("Nutrition configuration saved")


# ==========================================================
# 11. SAVE SOURCE REGISTER
# ==========================================================

def create_source_register():

    source_register = pd.DataFrame([

        {

            "source_id": "SRC001",

            "source_name": "NutriRecIndia19M",

            "source_type": "Synthetic dataset",

            "source_reference":
                "https://huggingface.co/datasets/"
                "darshvit20/NutriRecIndia19M",

            "usage": "Prototype food catalogue",

            "nutrition_imported": True,

            "nutrition_verified": False,

            "clinical_use_allowed": False,

            "status": "SYNTHETIC_ONLY"
        },

        {

            "source_id": "SRC002",

            "source_name":
                "Indian Food Composition Tables",

            "source_type":
                "Candidate food composition reference",

            "source_reference": "ICMR-NIN",

            "usage":
                "Indian ingredient nutrient verification",

            "nutrition_imported": False,

            "nutrition_verified": False,

            "clinical_use_allowed": False,

            "status": "PENDING_IMPORT"
        },

        {

            "source_id": "SRC003",

            "source_name": "USDA FoodData Central",

            "source_type":
                "Candidate food composition reference",

            "source_reference":
                "https://fdc.nal.usda.gov/",

            "usage":
                "Supplementary nutrient reference",

            "nutrition_imported": False,

            "nutrition_verified": False,

            "clinical_use_allowed": False,

            "status": "PENDING_IMPORT"
        }
    ])

    path = (
        NUTRITION_DIR
        / "nutrition_source_register.csv"
    )

    if not path.exists():

        source_register.to_csv(
            path,
            index=False
        )

    print("Nutrition source register available")


# ==========================================================
# 12. MAIN FUNCTION
# ==========================================================

def main():

    print("=" * 70)

    print(
        "NUTRICARE AI - NUTRITION DATABASE SETUP"
    )

    print("=" * 70)

    if not INPUT_FILE.exists():

        raise FileNotFoundError(INPUT_FILE)

    original_hash = file_hash(INPUT_FILE)

    # Load existing dataset

    df = load_food_dataset()

    # Prepare catalogue

    catalogue = prepare_food_catalogue(df)

    # Detect suspected defaults

    catalogue = detect_default_nutrition(
        catalogue
    )

    # Quality check

    catalogue = check_nutrition_quality(
        catalogue
    )

    # Create unique dish catalogue

    unique_dishes = (
        create_unique_dish_catalogue(catalogue)
    )

    # Create verification template

    template = create_verification_template(
        unique_dishes
    )

    # Save catalogue

    catalogue_path = (
        NUTRITION_DIR
        / "food_catalogue.csv"
    )

    catalogue.to_csv(
        catalogue_path,
        index=False
    )

    unique_path = (
        NUTRITION_DIR
        / "unique_dish_catalogue.csv"
    )

    unique_dishes.to_csv(
        unique_path,
        index=False
    )

    # Save verification template

    template_path = (
        NUTRITION_DIR
        / "nutrition_verification_template.csv"
    )

    if template_path.exists():

        print(
            "Existing verification template preserved"
        )

        # Save a fresh copy separately.

        template.to_csv(
            NUTRITION_DIR
            / "nutrition_verification_template_generated.csv",
            index=False
        )

    else:

        template.to_csv(
            template_path,
            index=False
        )

    # Create empty verified database

    database_created, existing_rows = (
        create_database_schema(template)
    )

    # Save configuration

    save_nutrition_config()

    # Save source register

    create_source_register()

    # Verify original dataset unchanged

    final_hash = file_hash(INPUT_FILE)

    source_unchanged = (
        original_hash == final_hash
    )

    if not source_unchanged:

        raise ValueError(
            "Original food dataset was modified"
        )

    # Final safety verification

    if catalogue["nutrition_verified"].any():

        raise ValueError(
            "Synthetic food marked as verified"
        )

    if catalogue["clinical_use_allowed"].any():

        raise ValueError(
            "Synthetic food marked as clinically usable"
        )

    if template["nutrition_verified"].any():

        raise ValueError(
            "Generated template marked as verified"
        )

    # Final statistics

    total_food_records = len(catalogue)

    default_records = int(
        catalogue[
            "suspected_default_nutrition"
        ].sum()
    )

    default_percentage = round(

        default_records
        / total_food_records
        * 100,

        2
    )

    summary = {

        "project": "NutriCare AI",

        "step": 33,

        "generated_at": (
            datetime.now()
            .astimezone()
            .isoformat()
        ),

        "total_food_records": int(
            total_food_records
        ),

        "unique_dish_names": int(
            catalogue["dish_name"].nunique()
        ),

        "unique_dish_groups": int(
            len(unique_dishes)
        ),

        "synthetic_food_records": int(
            len(catalogue)
        ),

        "suspected_default_records": (
            default_records
        ),

        "suspected_default_percentage": (
            default_percentage
        ),

        "invalid_synthetic_nutrition_records": int(
            catalogue[
                "synthetic_nutrition_invalid"
            ].sum()
        ),

        "verification_template_rows": int(
            len(template)
        ),

        "verified_database_created": (
            database_created
        ),

        "existing_database_rows": int(
            existing_rows
        ),

        "newly_verified_food_records": 0,

        "verified_source_imported": False,

        "clinical_food_records_approved": 0,

        "source_dataset_unchanged": (
            source_unchanged
        ),

        "source_dataset_sha256": (
            original_hash
        ),

        "model_retraining": False,

        "model_files_modified": False,

        "nutrition_verification": "PENDING",

        "allergen_verification": "PENDING",

        "doctor_approval": "PENDING",

        "clinical_validation": "PENDING",

        "clinical_deployment": "NOT APPROVED",

        "setup_status": "SUCCESS"
    }

    save_json(
        REPORT_DIR
        / "nutrition_database_setup_summary.json",
        summary
    )

    pd.DataFrame([summary]).to_csv(

        REPORT_DIR
        / "nutrition_database_setup_summary.csv",

        index=False
    )

    # Human readable report

    report_lines = [

        "NUTRICARE AI",

        "NUTRITION DATABASE SETUP REPORT",

        "=" * 70,

        ""
    ]

    for key, value in summary.items():

        report_lines.append(
            f"{key}: {value}"
        )

    (
        REPORT_DIR
        / "nutrition_database_setup_report.txt"
    ).write_text(

        "\n".join(report_lines),

        encoding="utf-8"
    )

    # Final terminal summary

    print("\n" + "=" * 70)

    print("FINAL NUTRITION DATABASE SETUP SUMMARY")

    print("=" * 70)

    print(
        "Total food records:",
        total_food_records
    )

    print(
        "Unique dish names:",
        summary["unique_dish_names"]
    )

    print(
        "Unique dish groups:",
        len(unique_dishes)
    )

    print(
        "Synthetic food records:",
        len(catalogue)
    )

    print(
        "Suspected default records:",
        default_records
    )

    print(
        "Suspected default percentage:",
        default_percentage,
        "%"
    )

    print(
        "Invalid synthetic nutrition records:",
        summary["invalid_synthetic_nutrition_records"]
    )

    print(
        "Verification template rows:",
        len(template)
    )

    print(
        "Existing verified database rows:",
        existing_rows
    )

    print("Newly verified food records: 0")

    print("Verified source imported: NO")

    print("Clinical food records approved: 0")

    print("Original food dataset unchanged: YES")

    print("Model retraining: NO")

    print("Model files modified: NO")

    print("Nutrition verification: PENDING")

    print("Allergen verification: PENDING")

    print("Doctor approval: PENDING")

    print("Clinical validation: PENDING")

    print("Clinical deployment: NOT APPROVED")

    print("Setup status: SUCCESS")

    print("\nNutrition database:", NUTRITION_DIR)

    print("Reports saved:", REPORT_DIR)

    print("Configuration:", CONFIG_DIR)

    print("\n" + "=" * 70)

    print("NUTRITION DATABASE SETUP COMPLETED")

    print("=" * 70)


# ==========================================================
# 13. EXECUTE MAIN FUNCTION
# ==========================================================

if __name__ == "__main__":
    main()
