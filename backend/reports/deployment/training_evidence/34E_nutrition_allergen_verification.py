
from pathlib import Path
from datetime import datetime
import hashlib
import json
import math

import pandas as pd


# ==========================================================
# NUTRICARE AI
# STEP 34E - NUTRITION AND ALLERGEN VERIFICATION
# ==========================================================

BASE = Path(__file__).resolve().parent.parent

NUTRITION_DIR = BASE / "data" / "nutrition"

REPORT_DIR = (
    BASE / "reports" / "nutrition" / "verification"
)

STAGING_FILE = (
    NUTRITION_DIR / "nutrition_import_staging.csv"
)

REVIEW_FILE = (
    NUTRITION_DIR / "nutrition_allergen_review.csv"
)

REPORT_DIR.mkdir(parents=True, exist_ok=True)


# ==========================================================
# 1. CONFIGURATION
# ==========================================================

REQUIRED_COLUMNS = [
    "dish_id",
    "dish_name",
    "cuisine_type",
    "source_food_name",
    "source_food_code",
    "source_file",
    "source_file_sha256",
    "source_dataframe_index",
    "matching_method",
    "similarity_score",
    "nutrition_basis",
    "serving_size_g",
    "calories_kcal",
    "protein_g",
    "carbs_g",
    "fat_g",
    "fiber_g",
    "saturated_fat_g",
    "sodium_mg",
    "potassium_mg",
    "phosphorus_mg",
    "calcium_mg",
    "iron_mg",
    "nutrition_verified",
    "clinical_use_allowed"
]

NUTRIENT_COLUMNS = [
    "calories_kcal",
    "protein_g",
    "carbs_g",
    "fat_g",
    "fiber_g",
    "saturated_fat_g",
    "sodium_mg",
    "potassium_mg",
    "phosphorus_mg",
    "calcium_mg",
    "iron_mg"
]

ALLERGEN_COLUMNS = [
    "contains_gluten",
    "contains_dairy",
    "contains_egg",
    "contains_nuts",
    "contains_soy",
    "contains_seafood",
    "contains_peanuts",
    "contains_sesame",
    "contains_mustard",
    "contains_other_allergens"
]

REVIEW_FLAGS = [
    "recipe_match_verified",
    "nutrition_units_verified",
    "serving_size_verified",
    "source_license_verified",
    "source_authenticity_verified",
    "ingredient_list_verified",
    "allergen_verified",
    "nutrition_verified",
    "doctor_approved",
    "clinical_use_allowed"
]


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


def save_csv(df, path):

    temporary = path.with_suffix(".tmp")

    df.to_csv(
        temporary,
        index=False,
        encoding="utf-8-sig"
    )

    temporary.replace(path)


def save_json(data, path):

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


def numeric_value(value):

    try:

        number = float(value)

        if not math.isfinite(number):
            return None

        if number < 0:
            return None

        return number

    except (ValueError, TypeError):

        return None


def is_true(value):

    return clean_text(value).lower() in {
        "true",
        "1",
        "yes"
    }


def validate_columns(df):

    missing = (
        set(REQUIRED_COLUMNS) - set(df.columns)
    )

    if missing:

        raise ValueError(
            f"Missing required columns: {sorted(missing)}"
        )


def create_review_id(row):

    values = [
        row["dish_id"],
        row["source_file_sha256"],
        row["source_dataframe_index"],
        row["source_food_code"]
    ]

    key = json.dumps(
        [clean_text(value) for value in values]
    )

    return (
        "REV_" +
        hashlib.sha256(
            key.encode("utf-8")
        ).hexdigest()[:20].upper()
    )


# ==========================================================
# 3. NUTRITION QUALITY CHECK
# ==========================================================

def check_nutrition(row):

    errors = []
    warnings = []

    nutrients = {}

    for column in NUTRIENT_COLUMNS:

        value = numeric_value(
            row.get(column)
        )

        nutrients[column] = value

        if value is None:

            errors.append(
                f"MISSING_OR_INVALID_{column}"
            )

    calories = nutrients["calories_kcal"]

    protein = nutrients["protein_g"]

    carbs = nutrients["carbs_g"]

    fat = nutrients["fat_g"]

    saturated_fat = nutrients["saturated_fat_g"]

    if calories is not None and calories == 0:

        warnings.append(
            "ZERO_ENERGY_REVIEW_REQUIRED"
        )

    if fat is not None and saturated_fat is not None:

        if saturated_fat > fat + 0.01:

            errors.append(
                "SATURATED_FAT_EXCEEDS_TOTAL_FAT"
            )

    # Energy consistency is a screening check only.
    # It does not establish nutrient accuracy.

    if all(
        value is not None
        for value in [
            calories,
            protein,
            carbs,
            fat
        ]
    ):

        estimated_energy = (
            protein * 4
            + carbs * 4
            + fat * 9
        )

        if calories > 0:

            difference = (
                abs(estimated_energy - calories)
                / calories
            )

            if difference > 0.30:

                warnings.append(
                    "ENERGY_MACRO_DIFFERENCE_REVIEW"
                )

    basis = clean_text(
        row.get("nutrition_basis")
    ).upper()

    if basis in {
        "",
        "UNKNOWN",
        "UNVERIFIED"
    }:

        warnings.append(
            "NUTRITION_BASIS_UNVERIFIED"
        )

    serving_size = numeric_value(
        row.get("serving_size_g")
    )

    if serving_size is None or serving_size == 0:

        warnings.append(
            "SERVING_SIZE_UNVERIFIED"
        )

    if not clean_text(row.get("ingredients")):

        warnings.append(
            "INGREDIENT_LIST_UNAVAILABLE"
        )

    if not clean_text(row.get("source_license")):

        warnings.append(
            "SOURCE_LICENSE_UNVERIFIED"
        )

    if not is_true(
        row.get("source_authenticity_verified")
    ):

        warnings.append(
            "SOURCE_AUTHENTICITY_UNVERIFIED"
        )

    return errors, warnings


# ==========================================================
# 4. SOURCE FILE INTEGRITY CHECK
# ==========================================================

def verify_source_file(row, cache):

    source_root = (
        NUTRITION_DIR / "sources"
    ).resolve()

    relative_path = clean_text(
        row["source_file"]
    ).replace("\\", "/")

    path = (
        source_root / relative_path
    ).resolve()

    if not path.is_relative_to(source_root):

        return False, "INVALID_SOURCE_PATH"

    if path.name.lower() != "indb.xlsx":

        return False, "UNSUPPORTED_SOURCE_FILE"

    if not path.is_file():

        return False, "SOURCE_FILE_MISSING"

    if path not in cache:

        cache[path] = file_hash(path)

    expected_hash = clean_text(
        row["source_file_sha256"]
    )

    if cache[path] != expected_hash:

        return False, "SOURCE_HASH_MISMATCH"

    return True, "SOURCE_HASH_MATCHED"


# ==========================================================
# 5. REVIEW PRIORITY
# ==========================================================

def determine_priority(row, errors, source_ok):

    if not source_ok:

        return "BLOCKED_SOURCE_INTEGRITY"

    if errors:

        return "BLOCKED_NUTRITION_ERRORS"

    method = clean_text(
        row.get("matching_method")
    ).upper()

    score = numeric_value(
        row.get("similarity_score")
    )

    if method == "EXACT_NAME":

        return "P1_EXACT_NAME_REVIEW"

    if score is not None and score >= 90:

        return "P2_HIGH_SIMILARITY_REVIEW"

    if score is not None and score >= 80:

        return "P3_MEDIUM_SIMILARITY_REVIEW"

    return "P4_LOW_SIMILARITY_REVIEW"


# ==========================================================
# 6. CREATE MANUAL REVIEW RECORD
# ==========================================================

def create_review_record(
    row,
    errors,
    warnings,
    source_ok,
    source_status
):

    record = row.to_dict()

    record["review_id"] = create_review_id(row)

    record["source_integrity_passed"] = source_ok

    record["source_integrity_status"] = source_status

    record["nutrition_schema_passed"] = (
        len(errors) == 0
    )

    record["nutrition_error_flags"] = (
        " | ".join(errors)
    )

    record["nutrition_warning_flags"] = (
        " | ".join(warnings)
    )

    record["review_priority"] = determine_priority(
        row,
        errors,
        source_ok
    )

    # Unknown allergens must never be treated as absent.

    for column in ALLERGEN_COLUMNS:

        record[column] = "UNKNOWN"

    record["allergens"] = ""

    record["allergen_status"] = "UNKNOWN"

    record["cross_contact_status"] = "UNKNOWN"

    record["allergen_evidence_reference"] = ""

    record["ingredient_evidence_reference"] = ""

    record["nutrition_basis_evidence"] = ""

    record["serving_size_evidence"] = ""

    record["source_license_evidence"] = ""

    record["source_authenticity_evidence"] = ""

    record["recipe_match_evidence"] = ""

    record["nutrition_evidence_reference"] = ""

    record["reviewed_nutrition_basis"] = ""

    record["reviewed_serving_size_g"] = ""

    record["reviewed_ingredients"] = ""

    record["reviewer_name"] = ""

    record["reviewer_role"] = ""

    record["reviewer_date"] = ""

    record["reviewer_notes"] = ""

    record["doctor_reviewed_by"] = ""

    record["doctor_reviewed_at"] = ""

    # No automatic verification or clinical approval.

    for column in REVIEW_FLAGS:

        record[column] = False

    record["review_decision"] = "PENDING"

    record["verification_status"] = "PENDING"

    record["doctor_review_status"] = "PENDING"

    record["record_status"] = (
        "BLOCKED"
        if errors or not source_ok
        else "AWAITING_MANUAL_REVIEW"
    )

    return record


# ==========================================================
# 7. MAIN FUNCTION
# ==========================================================

def main():

    print("=" * 70)

    print(
        "NUTRICARE AI - NUTRITION AND ALLERGEN VERIFICATION"
    )

    print("=" * 70)

    # ------------------------------------------------------
    # Load staging dataset
    # ------------------------------------------------------

    if not STAGING_FILE.is_file():

        raise FileNotFoundError(
            f"Missing staging dataset: {STAGING_FILE}"
        )

    staging_hash = file_hash(STAGING_FILE)

    staging = pd.read_csv(
        STAGING_FILE,
        low_memory=False
    )

    validate_columns(staging)

    if staging.empty:

        raise ValueError(
            "Nutrition staging dataset is empty"
        )

    print("\nINPUT DATASET")

    print(
        "Staged nutrition records:",
        len(staging)
    )

    print(
        "Unique dish groups:",
        staging["dish_id"].nunique()
    )

    # ------------------------------------------------------
    # Prevent unexpected approved input records
    # ------------------------------------------------------

    for column in REVIEW_FLAGS:

        if column in staging.columns:

            if staging[column].map(is_true).any():

                raise ValueError(
                    f"Unexpected approved input: {column}"
                )

    # ------------------------------------------------------
    # Preserve trained models
    # ------------------------------------------------------

    model_hashes = {

        path: file_hash(path)

        for path in (
            BASE / "models"
        ).rglob("*.joblib")
    }

    # ------------------------------------------------------
    # Process nutrition candidates
    # ------------------------------------------------------

    review_records = []

    source_cache = {}

    print("\nCHECKING NUTRITION RECORDS...")

    for _, row in staging.iterrows():

        errors, warnings = check_nutrition(row)

        source_ok, source_status = verify_source_file(
            row,
            source_cache
        )

        record = create_review_record(
            row,
            errors,
            warnings,
            source_ok,
            source_status
        )

        review_records.append(record)

    review = pd.DataFrame(review_records)

    if review["review_id"].duplicated().any():

        raise ValueError(
            "Duplicate review IDs detected"
        )

    if len(review) != len(staging):

        raise ValueError(
            "Review record count mismatch"
        )

    # ------------------------------------------------------
    # Separate review categories
    # ------------------------------------------------------

    exact_review = review.loc[
        review["review_priority"].eq(
            "P1_EXACT_NAME_REVIEW"
        )
    ].copy()

    fuzzy_review = review.loc[
        review["review_priority"].isin([
            "P2_HIGH_SIMILARITY_REVIEW",
            "P3_MEDIUM_SIMILARITY_REVIEW",
            "P4_LOW_SIMILARITY_REVIEW"
        ])
    ].copy()

    blocked = review.loc[
        review["record_status"].eq("BLOCKED")
    ].copy()

    warning_records = review.loc[
        review["nutrition_warning_flags"].ne("")
    ].copy()

    source_failures = review.loc[
        ~review["source_integrity_passed"]
    ].copy()

    # ------------------------------------------------------
    # Safety checks
    # ------------------------------------------------------

    for column in REVIEW_FLAGS:

        if review[column].map(is_true).any():

            raise ValueError(
                f"Unsafe automatic approval: {column}"
            )

    for column in ALLERGEN_COLUMNS:

        if not review[column].eq("UNKNOWN").all():

            raise ValueError(
                f"Unexpected allergen classification: {column}"
            )

    # ------------------------------------------------------
    # Verify original file integrity
    # ------------------------------------------------------

    staging_unchanged = (
        file_hash(STAGING_FILE) == staging_hash
    )

    if not staging_unchanged:

        raise ValueError(
            "Original staging dataset modified"
        )

    models_unchanged = all(

        path.is_file()

        and file_hash(path) == original_hash

        for path, original_hash
        in model_hashes.items()
    )

    if not models_unchanged:

        raise ValueError(
            "Model integrity verification failed"
        )

    sources_unchanged = all(

        path.is_file()

        and file_hash(path) == original_hash

        for path, original_hash
        in source_cache.items()
    )

    if not sources_unchanged:

        raise ValueError(
            "Source file integrity changed during review"
        )

    # ------------------------------------------------------
    # Preserve existing manual review work
    # ------------------------------------------------------

    review_output = REVIEW_FILE

    if REVIEW_FILE.is_file():

        timestamp = datetime.now().strftime(
            "%Y%m%d_%H%M%S_%f"
        )

        review_output = (

            NUTRITION_DIR /

            f"nutrition_allergen_review_{timestamp}.csv"
        )

        print(
            "\nExisting manual review preserved."
        )

    # ------------------------------------------------------
    # Save review datasets
    # ------------------------------------------------------

    save_csv(
        review,
        review_output
    )

    save_csv(
        exact_review,
        REPORT_DIR / "exact_match_review.csv"
    )

    save_csv(
        fuzzy_review,
        REPORT_DIR / "fuzzy_match_review.csv"
    )

    save_csv(
        blocked,
        REPORT_DIR / "blocked_nutrition_records.csv"
    )

    save_csv(
        warning_records,
        REPORT_DIR / "nutrition_review_warnings.csv"
    )

    save_csv(
        source_failures,
        REPORT_DIR / "source_integrity_failures.csv"
    )

    # ------------------------------------------------------
    # Missing nutrient report
    # ------------------------------------------------------

    missing_report = pd.DataFrame({

        "nutrient": NUTRIENT_COLUMNS,

        "missing_or_invalid_records": [

            int(
                review[column]
                .map(numeric_value)
                .isna()
                .sum()
            )

            for column in NUTRIENT_COLUMNS
        ]
    })

    save_csv(
        missing_report,
        REPORT_DIR / "missing_nutrient_report.csv"
    )

    # ------------------------------------------------------
    # Allergen verification report
    # ------------------------------------------------------

    allergen_report = pd.DataFrame({

        "allergen_field": ALLERGEN_COLUMNS,

        "unknown_records": [

            int(
                review[column].eq("UNKNOWN").sum()
            )

            for column in ALLERGEN_COLUMNS
        ],

        "verified_records": [
            0 for _ in ALLERGEN_COLUMNS
        ]
    })

    save_csv(
        allergen_report,
        REPORT_DIR / "allergen_verification_report.csv"
    )

    # ------------------------------------------------------
    # Review priority distribution
    # ------------------------------------------------------

    priority_report = (

        review["review_priority"]

        .value_counts()

        .rename_axis("review_priority")

        .reset_index(name="records")
    )

    save_csv(
        priority_report,
        REPORT_DIR / "review_priority_distribution.csv"
    )

    # ------------------------------------------------------
    # Dish-level review summary
    # ------------------------------------------------------

    dish_summary = (

        review.groupby(
            [
                "dish_id",
                "dish_name",
                "cuisine_type"
            ],
            dropna=False
        )

        .agg(

            candidate_count=(
                "review_id",
                "count"
            ),

            schema_passed_candidates=(
                "nutrition_schema_passed",
                "sum"
            ),

            source_integrity_passed_candidates=(
                "source_integrity_passed",
                "sum"
            )
        )

        .reset_index()
    )

    dish_summary["nutrition_verified"] = False

    dish_summary["allergen_verified"] = False

    dish_summary["doctor_approved"] = False

    dish_summary["review_status"] = "PENDING"

    save_csv(
        dish_summary,
        REPORT_DIR / "dish_verification_summary.csv"
    )

    # ------------------------------------------------------
    # Final summary
    # ------------------------------------------------------

    summary = {

        "project": "NutriCare AI",

        "step": "34E",

        "generated_at": (
            datetime.now().astimezone().isoformat()
        ),

        "staged_nutrition_records": len(staging),

        "review_records_created": len(review),

        "unique_dish_groups": int(
            review["dish_id"].nunique()
        ),

        "nutrition_schema_passed": int(
            review["nutrition_schema_passed"].sum()
        ),

        "source_integrity_passed": int(
            review["source_integrity_passed"].sum()
        ),

        "source_integrity_failures": len(
            source_failures
        ),

        "exact_match_review_candidates": len(
            exact_review
        ),

        "fuzzy_match_review_candidates": len(
            fuzzy_review
        ),

        "blocked_records": len(blocked),

        "nutrition_warning_records": len(
            warning_records
        ),

        "allergen_unknown_records": len(review),

        "verified_recipe_matches": 0,

        "verified_nutrition_records": 0,

        "verified_allergen_records": 0,

        "doctor_approved_records": 0,

        "clinical_food_records_approved": 0,

        "production_imported_records": 0,

        "original_staging_unchanged": staging_unchanged,

        "source_files_checked": len(source_cache),

        "source_files_unchanged": (
            sources_unchanged
            if source_cache
            else "NOT CHECKED"
        ),

        "model_files_checked": len(model_hashes),

        "model_files_unchanged": (
            models_unchanged
            if model_hashes
            else "NOT CHECKED"
        ),

        "model_retraining": False,

        "automatic_nutrition_approval": False,

        "automatic_allergen_approval": False,

        "nutrition_verification": "PENDING",

        "allergen_verification": "PENDING",

        "source_license_verification": "PENDING",

        "source_authenticity_verification": "PENDING",

        "doctor_approval": "PENDING",

        "fresh_independent_holdout": "PENDING",

        "clinical_validation": "PENDING",

        "clinical_deployment": "NOT APPROVED",

        "review_dataset": str(review_output),

        "verification_engine_status": "SUCCESS",

        "verification_status": (
            "AWAITING_MANUAL_REVIEW"
        )
    }

    save_json(
        summary,
        REPORT_DIR / "verification_summary.json"
    )

    save_csv(
        pd.DataFrame([summary]),
        REPORT_DIR / "verification_summary.csv"
    )

    # ------------------------------------------------------
    # Display results
    # ------------------------------------------------------

    print("\nREVIEW PRIORITY DISTRIBUTION")

    print(
        priority_report.to_string(index=False)
    )

    print("\nMISSING OR INVALID NUTRIENT VALUES")

    print(
        missing_report.to_string(index=False)
    )

    print("\nALLERGEN VERIFICATION")

    print(
        allergen_report.to_string(index=False)
    )

    print("\nSAMPLE REVIEW RECORDS")

    sample_columns = [
        "dish_name",
        "source_food_name",
        "similarity_score",
        "nutrition_schema_passed",
        "review_priority"
    ]

    print(

        review[sample_columns]

        .head(10)

        .to_string(index=False)
    )

    print("\n" + "=" * 70)

    print(
        "FINAL NUTRITION AND ALLERGEN VERIFICATION SUMMARY"
    )

    print("=" * 70)

    for key, value in summary.items():

        label = (
            key.replace("_", " ").capitalize()
        )

        print(f"{label}: {value}")

    print("\nReview dataset:", review_output)

    print("Reports saved:", REPORT_DIR)

    print(
        "\nACTION REQUIRED: "
        "Qualified manual nutrition, recipe and "
        "allergen review."
    )

    print("\n" + "=" * 70)

    print(
        "NUTRITION AND ALLERGEN REVIEW PREPARATION COMPLETED"
    )

    print("=" * 70)


# ==========================================================
# 8. EXECUTE MAIN FUNCTION
# ==========================================================

if __name__ == "__main__":
    main()
