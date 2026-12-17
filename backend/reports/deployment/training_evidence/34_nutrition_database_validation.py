
from pathlib import Path
from datetime import datetime
import hashlib
import json

import numpy as np
import pandas as pd


# ==========================================================
# NUTRICARE AI
# STEP 34 - NUTRITION DATABASE VALIDATION
# ==========================================================

BASE = Path(__file__).resolve().parent.parent

NUTRITION_DIR = BASE / "data" / "nutrition"
REPORT_DIR = BASE / "reports" / "nutrition"
CONFIG_DIR = BASE / "config"

CATALOGUE_FILE = (
    NUTRITION_DIR / "unique_dish_catalogue.csv"
)

TEMPLATE_FILE = (
    NUTRITION_DIR / "nutrition_verification_template.csv"
)

DATABASE_FILE = (
    NUTRITION_DIR / "verified_food_nutrition.csv"
)

IMPORT_FILE = (
    NUTRITION_DIR / "nutrition_import.csv"
)

CONFIG_FILE = (
    CONFIG_DIR / "nutrition_config.json"
)

REPORT_DIR.mkdir(parents=True, exist_ok=True)


# ==========================================================
# 1. VALIDATION CONFIGURATION
# ==========================================================

REQUIRED_TEXT_COLUMNS = [

    "dish_id",
    "dish_name",
    "recipe_id",
    "recipe_description",
    "ingredients",
    "preparation_method",
    "nutrition_basis",
    "diet_type",
    "nutrition_source",
    "source_reference",
    "source_version",
    "source_license",
    "source_access_date"
]

REQUIRED_NUMERIC_COLUMNS = [

    "serving_size_g",
    "calories_kcal",
    "protein_g",
    "carbs_g",
    "fat_g",
    "fiber_g"
]

OPTIONAL_NUMERIC_COLUMNS = [

    "sugar_g",
    "added_sugar_g",
    "saturated_fat_g",
    "sodium_mg",
    "potassium_mg",
    "phosphorus_mg",
    "calcium_mg",
    "iron_mg",
    "gi_score"
]

ALLERGEN_COLUMNS = [

    "contains_gluten",
    "contains_dairy",
    "contains_egg",
    "contains_nuts",
    "contains_soy",
    "contains_seafood"
]

ALLOWED_BASIS = {

    "per_100g",
    "per_serving"
}

ALLOWED_ALLERGEN_VALUES = {

    "yes",
    "no",
    "true",
    "false",
    "unknown"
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


def clean_text(value):

    if pd.isna(value):

        return ""

    return str(value).strip()


def is_missing(value):

    return clean_text(value) == ""


def numeric_value(value):

    if is_missing(value):

        return None

    try:

        result = float(value)

        if not np.isfinite(result):

            return None

        return result

    except (ValueError, TypeError):

        return None


def read_csv(path):

    return pd.read_csv(

        path,

        dtype=str,

        keep_default_na=False
    )


# ==========================================================
# 3. VERIFY REQUIRED FILES
# ==========================================================

def verify_required_files():

    print("\nREQUIRED FILE VERIFICATION")

    required_files = [

        CATALOGUE_FILE,
        TEMPLATE_FILE,
        DATABASE_FILE,
        CONFIG_FILE
    ]

    for path in required_files:

        if not path.is_file():

            raise FileNotFoundError(

                f"Required file missing: {path}"
            )

        print(path.name, ": SUCCESS")

    return {

        str(path): file_hash(path)

        for path in required_files
    }


# ==========================================================
# 4. LOAD EXISTING DATABASE
# ==========================================================

def load_database():

    print("\nLOADING NUTRITION DATABASE")

    catalogue = read_csv(CATALOGUE_FILE)

    template = read_csv(TEMPLATE_FILE)

    database = read_csv(DATABASE_FILE)

    config = json.loads(

        CONFIG_FILE.read_text(
            encoding="utf-8"
        )
    )

    if catalogue.empty:

        raise ValueError(
            "Dish catalogue is empty"
        )

    if catalogue["dish_id"].duplicated().any():

        raise ValueError(
            "Duplicate catalogue dish IDs detected"
        )

    if list(template.columns) != list(database.columns):

        raise ValueError(
            "Nutrition database schema mismatch"
        )

    required_columns = (

        REQUIRED_TEXT_COLUMNS
        + REQUIRED_NUMERIC_COLUMNS
        + OPTIONAL_NUMERIC_COLUMNS
        + ALLERGEN_COLUMNS
        + [

            "allergens",
            "allergen_status",
            "nutrition_verified",
            "verification_status",
            "doctor_review_status",
            "clinical_use_allowed",
            "record_status"
        ]
    )

    missing_columns = [

        column

        for column in required_columns

        if column not in template.columns
    ]

    if missing_columns:

        raise ValueError(

            f"Missing schema columns: {missing_columns}"
        )

    print("Catalogue dish groups:", len(catalogue))

    print("Verification template rows:", len(template))

    print("Existing database rows:", len(database))

    print("Database schema: SUCCESS")

    print(

        "Development mode:",

        config.get(
            "development_mode",
            "UNKNOWN"
        )
    )

    return catalogue, template, database


# ==========================================================
# 5. CREATE NUTRITION IMPORT FILE
# ==========================================================

def create_import_file(template):

    print("\nNUTRITION IMPORT FILE")

    if IMPORT_FILE.exists():

        print("Existing import file preserved")

    else:

        template.iloc[0:0].to_csv(

            IMPORT_FILE,

            index=False
        )

        print("Empty nutrition import file created")

    imported = read_csv(IMPORT_FILE)

    if list(imported.columns) != list(template.columns):

        raise ValueError(

            "Nutrition import schema mismatch. "
            "Use the Step 33 template columns."
        )

    print("Imported nutrition rows:", len(imported))

    return imported


# ==========================================================
# 6. VALIDATE INDIVIDUAL NUTRITION RECORD
# ==========================================================

def validate_record(row, dish_lookup):

    errors = []

    warnings = []

    # ------------------------------------------------------
    # Required text fields
    # ------------------------------------------------------

    for column in REQUIRED_TEXT_COLUMNS:

        if is_missing(row[column]):

            errors.append(

                f"Missing required field: {column}"
            )

    # ------------------------------------------------------
    # Catalogue relationship
    # ------------------------------------------------------

    dish_id = clean_text(row["dish_id"])

    dish_name = clean_text(
        row["dish_name"]
    ).lower()

    if dish_id not in dish_lookup:

        errors.append("Unknown dish ID")

    elif dish_lookup[dish_id] != dish_name:

        errors.append(
            "Dish ID and dish name mismatch"
        )

    # ------------------------------------------------------
    # Nutrition basis
    # ------------------------------------------------------

    basis = clean_text(
        row["nutrition_basis"]
    ).lower()

    if basis not in ALLOWED_BASIS:

        errors.append("Invalid nutrition basis")

    # ------------------------------------------------------
    # Required numeric values
    # ------------------------------------------------------

    numeric = {}

    for column in REQUIRED_NUMERIC_COLUMNS:

        value = numeric_value(row[column])

        numeric[column] = value

        if value is None:

            errors.append(

                f"Missing or invalid numeric value: {column}"
            )

        elif value < 0:

            errors.append(

                f"Negative numeric value: {column}"
            )

    serving = numeric.get("serving_size_g")

    if serving is not None and serving <= 0:

        errors.append(
            "Serving size must be greater than zero"
        )

    # ------------------------------------------------------
    # Optional numeric values
    # ------------------------------------------------------

    for column in OPTIONAL_NUMERIC_COLUMNS:

        raw = row[column]

        value = numeric_value(raw)

        numeric[column] = value

        if is_missing(raw):

            warnings.append(

                f"Optional nutrient unavailable: {column}"
            )

        elif value is None or value < 0:

            errors.append(

                f"Invalid optional nutrient: {column}"
            )

    # ------------------------------------------------------
    # Glycemic index
    # ------------------------------------------------------

    gi = numeric.get("gi_score")

    if gi is not None and gi > 100:

        warnings.append(

            "GI above 100 requires source review"
        )

    # ------------------------------------------------------
    # Nutrient consistency checks
    # ------------------------------------------------------

    protein = numeric.get("protein_g")

    carbs = numeric.get("carbs_g")

    fat = numeric.get("fat_g")

    calories = numeric.get("calories_kcal")

    sugar = numeric.get("sugar_g")

    added_sugar = numeric.get("added_sugar_g")

    saturated_fat = numeric.get("saturated_fat_g")

    if sugar is not None and carbs is not None:

        if sugar > carbs + 0.1:

            errors.append(
                "Sugar exceeds total carbohydrates"
            )

    if added_sugar is not None and sugar is not None:

        if added_sugar > sugar + 0.1:

            errors.append(
                "Added sugar exceeds total sugar"
            )

    if saturated_fat is not None and fat is not None:

        if saturated_fat > fat + 0.1:

            errors.append(
                "Saturated fat exceeds total fat"
            )

    # ------------------------------------------------------
    # Macronutrient mass check
    # ------------------------------------------------------

    if all(

        value is not None

        for value in [protein, carbs, fat]
    ):

        total_macros = protein + carbs + fat

        basis_mass = None

        if basis == "per_100g":

            basis_mass = 100.0

        elif basis == "per_serving":

            basis_mass = serving

        if basis_mass is not None:

            if total_macros > basis_mass * 1.02:

                errors.append(

                    "Macronutrient mass exceeds nutrition basis"
                )

    # ------------------------------------------------------
    # Approximate energy consistency
    # This is a screening warning, not proof of validity.
    # ------------------------------------------------------

    if all(

        value is not None

        for value in [
            protein,
            carbs,
            fat,
            calories
        ]
    ):

        estimated_energy = (

            protein * 4
            + carbs * 4
            + fat * 9
        )

        difference = abs(

            estimated_energy - calories
        )

        tolerance = max(

            30.0,

            calories * 0.20
        )

        if difference > tolerance:

            warnings.append(

                "Energy and macronutrients require review"
            )

    # ------------------------------------------------------
    # Nutrition source checks
    # ------------------------------------------------------

    source = clean_text(
        row["nutrition_source"]
    ).lower()

    reference = clean_text(
        row["source_reference"]
    ).lower()

    combined_source = source + " " + reference

    if (

        "nutrirecindia19m" in combined_source

        or "synthetic" in combined_source
    ):

        errors.append(

            "Synthetic nutrition source is not accepted"
        )

    source_date = clean_text(
        row["source_access_date"]
    )

    if source_date:

        parsed_date = pd.to_datetime(

            source_date,

            format="%Y-%m-%d",

            errors="coerce"
        )

        if pd.isna(parsed_date):

            errors.append(

                "Source access date must use YYYY-MM-DD"
            )

        elif parsed_date.date() > datetime.now().date():

            errors.append(

                "Source access date is in the future"
            )

    # ------------------------------------------------------
    # Allergen information
    # ------------------------------------------------------

    unknown_allergens = []

    for column in ALLERGEN_COLUMNS:

        value = clean_text(
            row[column]
        ).lower()

        if not value or value == "unknown":

            unknown_allergens.append(column)

        elif value not in ALLOWED_ALLERGEN_VALUES:

            errors.append(

                f"Invalid allergen value: {column}"
            )

    if unknown_allergens:

        warnings.append(

            "Unknown allergen fields: "

            + ", ".join(unknown_allergens)
        )

    if is_missing(row["allergens"]):

        warnings.append(

            "Complete allergen information unavailable"
        )

    # ------------------------------------------------------
    # Final record result
    # ------------------------------------------------------

    return errors, warnings


# ==========================================================
# 7. VALIDATE DATASET
# ==========================================================

def validate_dataset(df, catalogue, origin):

    print(f"\nVALIDATING: {origin}")

    dish_lookup = dict(

        zip(

            catalogue["dish_id"],

            catalogue["dish_name"]
            .str.strip()
            .str.lower()
        )
    )

    valid_records = []

    rejected_records = []

    validation_results = []

    duplicate_mask = df.duplicated(

        subset=["dish_id", "recipe_id"],

        keep=False
    )

    for position, (_, row) in enumerate(df.iterrows()):

        errors, warnings = validate_record(

            row,

            dish_lookup
        )

        if duplicate_mask.iloc[position]:

            errors.append(

                "Duplicate dish and recipe ID combination"
            )

        record = row.to_dict()

        # Automated checks cannot establish verification.
        # All generated review candidates remain unapproved.

        record["nutrition_verified"] = False

        record["clinical_use_allowed"] = False

        record["doctor_review_status"] = "PENDING"

        record["allergen_status"] = "PENDING_REVIEW"

        record["verified_by"] = ""

        record["verified_at"] = ""

        record["doctor_reviewed_by"] = ""

        record["doctor_reviewed_at"] = ""

        if errors:

            status = "REJECTED"

            record["verification_status"] = (

                "VALIDATION_FAILED"
            )

            record["record_status"] = (

                "REJECTED_BY_SCHEMA_VALIDATION"
            )

        else:

            status = "PASSED_SCHEMA_CHECKS"

            record["verification_status"] = (

                "PENDING_SOURCE_REVIEW"
            )

            record["record_status"] = (

                "AWAITING_MANUAL_VERIFICATION"
            )

        record["validation_origin"] = origin

        record["validation_errors"] = (

            " | ".join(errors)
        )

        record["validation_warnings"] = (

            " | ".join(warnings)
        )

        if errors:

            rejected_records.append(record)

        else:

            valid_records.append(record)

        validation_results.append({

            "origin": origin,

            "row_number": position + 2,

            "dish_id": clean_text(
                row["dish_id"]
            ),

            "dish_name": clean_text(
                row["dish_name"]
            ),

            "recipe_id": clean_text(
                row["recipe_id"]
            ),

            "status": status,

            "error_count": len(errors),

            "warning_count": len(warnings),

            "errors": " | ".join(errors),

            "warnings": " | ".join(warnings)
        })

    print("Input records:", len(df))

    print("Schema checks passed:", len(valid_records))

    print("Rejected records:", len(rejected_records))

    return (

        valid_records,

        rejected_records,

        validation_results
    )


# ==========================================================
# 8. SAVE VALIDATION RESULTS
# ==========================================================

def save_validation_results(

    template,

    valid_records,

    rejected_records,

    validation_results
):

    output_columns = list(template.columns) + [

        "validation_origin",

        "validation_errors",

        "validation_warnings"
    ]

    valid_df = pd.DataFrame(

        valid_records,

        columns=output_columns
    )

    rejected_df = pd.DataFrame(

        rejected_records,

        columns=output_columns
    )

    result_columns = [

        "origin",

        "row_number",

        "dish_id",

        "dish_name",

        "recipe_id",

        "status",

        "error_count",

        "warning_count",

        "errors",

        "warnings"
    ]

    result_df = pd.DataFrame(

        validation_results,

        columns=result_columns
    )

    valid_df.to_csv(

        NUTRITION_DIR
        / "nutrition_review_candidates.csv",

        index=False
    )

    rejected_df.to_csv(

        REPORT_DIR
        / "rejected_nutrition_records.csv",

        index=False
    )

    result_df.to_csv(

        REPORT_DIR
        / "nutrition_validation_details.csv",

        index=False
    )

    print("\nVALIDATION FILES SAVED")

    return valid_df, rejected_df, result_df


# ==========================================================
# 9. MAIN FUNCTION
# ==========================================================

def main():

    print("=" * 70)

    print(
        "NUTRICARE AI - NUTRITION DATABASE VALIDATION"
    )

    print("=" * 70)

    original_hashes = verify_required_files()

    catalogue, template, database = load_database()

    imported = create_import_file(template)

    original_hashes[str(IMPORT_FILE)] = file_hash(

        IMPORT_FILE
    )

    valid_records = []

    rejected_records = []

    validation_results = []

    # Validate both imported and existing records.
    # Neither source is overwritten.

    for origin, df in [

        ("nutrition_import", imported),

        ("existing_database", database)
    ]:

        valid, rejected, results = validate_dataset(

            df,

            catalogue,

            origin
        )

        valid_records.extend(valid)

        rejected_records.extend(rejected)

        validation_results.extend(results)

    valid_df, rejected_df, result_df = (

        save_validation_results(

            template,

            valid_records,

            rejected_records,

            validation_results
        )
    )

    total_records = len(imported) + len(database)

    total_valid = len(valid_df)

    total_rejected = len(rejected_df)

    if total_valid + total_rejected != total_records:

        raise ValueError(

            "Validation record count mismatch"
        )

    # ------------------------------------------------------
    # Source file integrity verification
    # ------------------------------------------------------

    unchanged = all(

        file_hash(Path(path)) == original_hash

        for path, original_hash

        in original_hashes.items()
    )

    if not unchanged:

        raise ValueError(

            "Protected nutrition source file was modified"
        )

    # ------------------------------------------------------
    # Final validation status
    # ------------------------------------------------------

    if total_records == 0:

        validation_status = (

            "WAITING_FOR_NUTRITION_DATA"
        )

    elif total_rejected > 0:

        validation_status = (

            "REVIEW_VALIDATION_ERRORS"
        )

    else:

        validation_status = (

            "SCHEMA_CHECKS_PASSED_SOURCE_REVIEW_PENDING"
        )

    warning_count = (

        int(result_df["warning_count"].sum())

        if not result_df.empty

        else 0
    )

    error_count = (

        int(result_df["error_count"].sum())

        if not result_df.empty

        else 0
    )

    summary = {

        "project": "NutriCare AI",

        "step": 34,

        "generated_at": (

            datetime.now()
            .astimezone()
            .isoformat()
        ),

        "catalogue_dish_groups": int(

            len(catalogue)
        ),

        "verification_template_rows": int(

            len(template)
        ),

        "imported_nutrition_records": int(

            len(imported)
        ),

        "existing_database_records": int(

            len(database)
        ),

        "total_records_checked": int(

            total_records
        ),

        "schema_checks_passed": int(

            total_valid
        ),

        "rejected_records": int(

            total_rejected
        ),

        "validation_errors": error_count,

        "validation_warnings": warning_count,

        "newly_verified_records": 0,

        "clinical_food_records_approved": 0,

        "source_files_unchanged": unchanged,

        "nutrition_source_authenticity_verified": False,

        "manual_nutrition_verification": "PENDING",

        "allergen_verification": "PENDING",

        "doctor_approval": "PENDING",

        "fresh_independent_holdout": "PENDING",

        "clinical_validation": "PENDING",

        "clinical_deployment": "NOT APPROVED",

        "validation_status": validation_status,

        "validation_engine_status": "SUCCESS"
    }

    save_json(

        REPORT_DIR
        / "nutrition_validation_summary.json",

        summary
    )

    pd.DataFrame([summary]).to_csv(

        REPORT_DIR
        / "nutrition_validation_summary.csv",

        index=False
    )

    report_lines = [

        "NUTRICARE AI",

        "NUTRITION DATABASE VALIDATION REPORT",

        "=" * 70,

        ""
    ]

    for key, value in summary.items():

        report_lines.append(

            f"{key}: {value}"
        )

    (

        REPORT_DIR
        / "nutrition_validation_report.txt"

    ).write_text(

        "\n".join(report_lines),

        encoding="utf-8"
    )

    # ------------------------------------------------------
    # Terminal summary
    # ------------------------------------------------------

    print("\n" + "=" * 70)

    print(
        "FINAL NUTRITION DATABASE VALIDATION SUMMARY"
    )

    print("=" * 70)

    print("Catalogue dish groups:", len(catalogue))

    print("Verification template rows:", len(template))

    print("Imported nutrition records:", len(imported))

    print("Existing database records:", len(database))

    print("Total records checked:", total_records)

    print("Schema checks passed:", total_valid)

    print("Rejected records:", total_rejected)

    print("Validation errors:", error_count)

    print("Validation warnings:", warning_count)

    print("Newly verified nutrition records: 0")

    print("Clinical food records approved: 0")

    print("Source files unchanged: YES")

    print("Source authenticity verified: NO")

    print("Model retraining: NO")

    print("Model files modified: NO")

    print("Nutrition verification: PENDING")

    print("Allergen verification: PENDING")

    print("Doctor approval: PENDING")

    print("Fresh independent holdout: PENDING")

    print("Clinical validation: PENDING")

    print("Clinical deployment: NOT APPROVED")

    print("Validation status:", validation_status)

    print("Validation engine status: SUCCESS")

    if total_records == 0:

        print(

            "\nACTION REQUIRED: Import real, "
            "source-backed nutrition records."
        )

    print("\nImport file:", IMPORT_FILE)

    print("Reports saved:", REPORT_DIR)

    print("\n" + "=" * 70)

    print("NUTRITION VALIDATION ENGINE COMPLETED")

    print("=" * 70)


# ==========================================================
# 10. EXECUTE MAIN FUNCTION
# ==========================================================

if __name__ == "__main__":
    main()
