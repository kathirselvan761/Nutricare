
from pathlib import Path
from datetime import datetime
import hashlib
import json
import math
import re
import unicodedata

import pandas as pd


# ==========================================================
# NUTRICARE AI
# STEP 34D - CORRECTED NUTRITION DATA IMPORT
# ==========================================================

BASE = Path(__file__).resolve().parent.parent

NUTRITION_DIR = BASE / "data" / "nutrition"

SOURCE_DIR = NUTRITION_DIR / "sources"

REPORT_DIR = (
    BASE / "reports" / "nutrition" / "nutrition_import"
)

# IMPORTANT FIX:
# Use filtered INDB candidates only.

CANDIDATE_FILE = (
    NUTRITION_DIR /
    "food_recipe_match_candidates_indb.csv"
)

ORIGINAL_CANDIDATE_FILE = (
    NUTRITION_DIR /
    "food_recipe_match_candidates.csv"
)

IMPORT_TEMPLATE = (
    NUTRITION_DIR / "nutrition_import.csv"
)

OUTPUT_FILE = (
    NUTRITION_DIR / "nutrition_import_staging.csv"
)

SOURCE_SHEET = "Nutrient Data"

SOURCE_FILENAME = "INDB.xlsx"

REPORT_DIR.mkdir(parents=True, exist_ok=True)


# ==========================================================
# 1. NUTRIENT COLUMN MAPPING
# ==========================================================

NUTRIENT_MAPPING = {

    "energy_kcal": "calories_kcal",
    "protein_g": "protein_g",
    "carb_g": "carbs_g",
    "fat_g": "fat_g",
    "fibre_g": "fiber_g",
    "sodium_mg": "sodium_mg",
    "potassium_mg": "potassium_mg",
    "phosphorus_mg": "phosphorus_mg",
    "calcium_mg": "calcium_mg",
    "iron_mg": "iron_mg"
}


REQUIRED_CANDIDATE_COLUMNS = [

    "dish_id",
    "dish_name",
    "cuisine_type",
    "candidate_rank",
    "source_food_name",
    "source_file",
    "sheet_name",
    "source_dataframe_index",
    "source_food_column",
    "matching_method",
    "similarity_score"
]


REQUIRED_SOURCE_COLUMNS = [

    "food_code",
    "food_name",
    "primarysource",
    "servings_unit",
    "freesugar_g",
    "sfa_mg",

    *NUTRIENT_MAPPING.keys()
]


REQUIRED_TEMPLATE_COLUMNS = [

    "dish_id",
    "dish_name",
    "cuisine_type",
    "nutrition_basis",
    "serving_size_g",
    "saturated_fat_g",
    "nutrition_verified",
    "clinical_use_allowed",

    *NUTRIENT_MAPPING.values()
]


APPROVAL_COLUMNS = [

    "recipe_match_verified",
    "nutrition_units_verified",
    "serving_size_verified",
    "source_license_verified",
    "source_authenticity_verified",
    "nutrition_verified",
    "allergen_verified",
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


def normalize_name(value):

    if pd.isna(value):
        return ""

    value = unicodedata.normalize(
        "NFKC",
        str(value)
    ).casefold().strip()

    value = re.sub(
        r"[^\w\s]",
        " ",
        value
    )

    value = value.replace("_", " ")

    return " ".join(value.split())


def clean_text(value):

    if pd.isna(value):
        return ""

    return str(value).strip()


def numeric_value(value):

    if pd.isna(value):
        return None

    if isinstance(value, bool):
        return None

    try:

        number = float(value)

        if not math.isfinite(number):
            return None

        if number < 0:
            return None

        return number

    except (ValueError, TypeError):

        return None


def validate_columns(df, required, name):

    missing = (
        set(required) - set(df.columns)
    )

    if missing:

        raise ValueError(
            f"{name} missing columns: "
            f"{sorted(missing)}"
        )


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


def save_csv(df, path):

    df.to_csv(

        path,
        index=False,
        encoding="utf-8-sig"
    )


def get_source_filename(value):

    return (
        str(value)
        .replace("\\", "/")
        .split("/")[-1]
    )


def parse_source_index(value):

    number = float(value)

    if not math.isfinite(number):

        raise ValueError(
            "Invalid source index"
        )

    if not number.is_integer() or number < 0:

        raise ValueError(
            "Invalid source index"
        )

    return int(number)


# ==========================================================
# 3. SOURCE PATH VERIFICATION
# ==========================================================

def resolve_source(relative_path):

    relative_path = (
        str(relative_path)
        .replace("\\", "/")
    )

    root = SOURCE_DIR.resolve()

    path = (
        root / relative_path
    ).resolve()

    if not path.is_relative_to(root):

        raise ValueError(
            "Source path outside allowed directory"
        )

    if not path.is_file():

        raise FileNotFoundError(
            f"Source file missing: {path}"
        )

    if path.name.casefold() != (
        SOURCE_FILENAME.casefold()
    ):

        raise ValueError(
            f"Unsupported source file: {path.name}"
        )

    return path


# ==========================================================
# 4. LOAD INPUT DATASETS
# ==========================================================

def load_inputs():

    required_files = [

        CANDIDATE_FILE,
        ORIGINAL_CANDIDATE_FILE,
        IMPORT_TEMPLATE
    ]

    for path in required_files:

        if not path.is_file():

            raise FileNotFoundError(
                f"Required file missing: {path}"
            )

    candidates = pd.read_csv(

        CANDIDATE_FILE,
        dtype=str,
        keep_default_na=False
    )

    original_candidates = pd.read_csv(

        ORIGINAL_CANDIDATE_FILE,
        dtype=str,
        keep_default_na=False
    )

    template = pd.read_csv(

        IMPORT_TEMPLATE,
        nrows=0
    )

    validate_columns(

        candidates,
        REQUIRED_CANDIDATE_COLUMNS,
        "Filtered recipe candidates"
    )

    validate_columns(

        original_candidates,
        REQUIRED_CANDIDATE_COLUMNS,
        "Original recipe candidates"
    )

    validate_columns(

        template,
        REQUIRED_TEMPLATE_COLUMNS,
        "Nutrition import template"
    )

    if candidates.empty:

        raise ValueError(
            "Filtered candidate dataset is empty"
        )

    if candidates["dish_id"].str.strip().eq("").any():

        raise ValueError(
            "Missing dish IDs"
        )

    print("\nINPUT INFORMATION")

    print(
        "Original candidates:",
        len(original_candidates)
    )

    print(
        "Filtered candidates:",
        len(candidates)
    )

    print(
        "Filtered dish groups:",
        candidates["dish_id"].nunique()
    )

    print(
        "Import template columns:",
        len(template.columns)
    )

    return (

        candidates,
        original_candidates,
        list(template.columns)
    )


# ==========================================================
# 5. VERIFY FILTERED SOURCE SELECTION
# ==========================================================

def verify_source_selection(candidates):

    filenames = (
        candidates["source_file"]
        .map(get_source_filename)
        .str.casefold()
    )

    valid_source = (

        filenames.eq("indb.xlsx")

        &

        candidates["sheet_name"]
        .str.strip()
        .eq(SOURCE_SHEET)
    )

    invalid_candidates = (
        candidates.loc[~valid_source].copy()
    )

    save_csv(

        invalid_candidates,

        REPORT_DIR /
        "unexpected_source_candidates.csv"
    )

    if not invalid_candidates.empty:

        raise ValueError(

            "Filtered dataset contains unexpected "
            "source files or sheets. "
            "Run 34D_fix_source_candidates.py again."
        )

    print("\nSOURCE SELECTION")

    print("Allowed source:", SOURCE_FILENAME)

    print("Allowed sheet:", SOURCE_SHEET)

    print(
        "Unexpected source candidates:",
        len(invalid_candidates)
    )

    print("Source selection verification: SUCCESS")


# ==========================================================
# 6. LOAD INDB SOURCE
# ==========================================================

def load_source(path, sheet, cache):

    if sheet != SOURCE_SHEET:

        raise ValueError(
            f"Unexpected source sheet: {sheet}"
        )

    key = (str(path), sheet)

    if key in cache:

        return cache[key]

    df = pd.read_excel(

        path,

        sheet_name=sheet,

        engine="openpyxl"
    )

    validate_columns(

        df,

        REQUIRED_SOURCE_COLUMNS,

        "INDB nutrition source"
    )

    cache[key] = df

    print("\nSOURCE DATASET LOADED")

    print("File:", path.name)

    print("Sheet:", sheet)

    print("Rows:", len(df))

    print("Columns:", len(df.columns))

    return df


# ==========================================================
# 7. VERIFY SOURCE ROW
# ==========================================================

def verify_source_row(candidate, source):

    index = parse_source_index(

        candidate["source_dataframe_index"]
    )

    if index >= len(source):

        raise IndexError(
            f"Source index outside dataset: {index}"
        )

    if candidate["source_food_column"] != "food_name":

        raise ValueError(
            "Unexpected source food column"
        )

    row = source.iloc[index]

    expected_name = normalize_name(

        candidate["source_food_name"]
    )

    actual_name = normalize_name(

        row["food_name"]
    )

    if not expected_name:

        raise ValueError(
            "Missing expected source food name"
        )

    if expected_name != actual_name:

        raise ValueError(

            f"Source row mismatch at index {index}: "
            f"{expected_name} != {actual_name}"
        )

    food_code = clean_text(

        row["food_code"]
    )

    if not food_code:

        raise ValueError(
            "Missing source food code"
        )

    return row, index


# ==========================================================
# 8. EXTRACT NUTRIENT VALUES
# ==========================================================

def extract_nutrients(row):

    nutrients = {}

    missing_fields = []

    for source_column, target_column in (
        NUTRIENT_MAPPING.items()
    ):

        value = numeric_value(
            row[source_column]
        )

        nutrients[target_column] = value

        if value is None:

            missing_fields.append(
                target_column
            )

    # ------------------------------------------------------
    # Saturated fat: milligrams to grams
    # ------------------------------------------------------

    saturated_fat_mg = numeric_value(

        row["sfa_mg"]
    )

    nutrients["saturated_fat_g"] = (

        saturated_fat_mg / 1000

        if saturated_fat_mg is not None

        else None
    )

    if saturated_fat_mg is None:

        missing_fields.append(
            "saturated_fat_g"
        )

    # ------------------------------------------------------
    # Free sugar is NOT total sugar or added sugar
    # ------------------------------------------------------

    nutrients["free_sugar_g"] = numeric_value(

        row["freesugar_g"]
    )

    if nutrients["free_sugar_g"] is None:

        missing_fields.append(
            "free_sugar_g"
        )

    # ------------------------------------------------------
    # Preserve source serving-based nutrient values
    # ------------------------------------------------------

    for source_column, target_column in (
        NUTRIENT_MAPPING.items()
    ):

        serving_column = (

            f"unit_serving_{source_column}"
        )

        nutrients[

            f"source_serving_{target_column}"

        ] = numeric_value(

            row.get(serving_column)
        )

    serving_sfa = numeric_value(

        row.get("unit_serving_sfa_mg")
    )

    nutrients["source_serving_saturated_fat_g"] = (

        serving_sfa / 1000

        if serving_sfa is not None

        else None
    )

    nutrients["source_serving_free_sugar_g"] = (

        numeric_value(

            row.get(
                "unit_serving_freesugar_g"
            )
        )
    )

    return nutrients, missing_fields


# ==========================================================
# 9. NUTRIENT CONSISTENCY CHECKS
# ==========================================================

def nutrition_checks(nutrients):

    warnings = []

    required_macros = [

        "calories_kcal",
        "protein_g",
        "carbs_g",
        "fat_g",
        "fiber_g"
    ]

    for column in required_macros:

        if nutrients.get(column) is None:

            warnings.append(

                f"MISSING_OR_INVALID_{column}"
            )

    fat = nutrients.get("fat_g")

    saturated_fat = nutrients.get(

        "saturated_fat_g"
    )

    if fat is not None and saturated_fat is not None:

        if saturated_fat > fat + 0.01:

            warnings.append(

                "SATURATED_FAT_EXCEEDS_TOTAL_FAT"
            )

    serving_fat = nutrients.get(

        "source_serving_fat_g"
    )

    serving_sfa = nutrients.get(

        "source_serving_saturated_fat_g"
    )

    if serving_fat is not None and serving_sfa is not None:

        if serving_sfa > serving_fat + 0.01:

            warnings.append(

                "SERVING_SATURATED_FAT_EXCEEDS_TOTAL_FAT"
            )

    return warnings


# ==========================================================
# 10. CREATE NUTRITION STAGING RECORD
# ==========================================================

def create_record(

    candidate,
    row,
    index,
    template_columns,
    source_path,
    source_hash
):

    record = {

        column: None

        for column in template_columns
    }

    nutrients, missing_fields = (

        extract_nutrients(row)
    )

    warnings = nutrition_checks(

        nutrients
    )

    record.update(nutrients)

    exact_match = (

        candidate["matching_method"]
        .strip()
        .upper()
        == "EXACT_NAME"
    )

    record.update({

        "dish_id": candidate["dish_id"],

        "dish_name": candidate["dish_name"],

        "cuisine_type": candidate["cuisine_type"],

        "recipe_id": None,

        "recipe_description": None,

        "ingredients": None,

        "preparation_method": None,

        "serving_size_g": None,

        "nutrition_basis": "UNVERIFIED",

        "sugar_g": None,

        "added_sugar_g": None,

        "gi_score": None,

        "diet_type": None,

        "allergens": None,

        "contains_gluten": None,

        "contains_dairy": None,

        "contains_egg": None,

        "contains_nuts": None,

        "contains_soy": None,

        "contains_seafood": None,

        "nutrition_source": (
            "Indian Nutrient Databank (INDB)"
        ),

        "source_reference": (

            f"{candidate['source_file']} | "

            f"{candidate['sheet_name']} | "

            f"DataFrame index {index}"
        ),

        "source_food_code": clean_text(
            row["food_code"]
        ),

        "source_food_name": clean_text(
            row["food_name"]
        ),

        "source_primary_reference": clean_text(
            row["primarysource"]
        ),

        "source_version": source_path.parent.name,

        "source_license": None,

        "source_access_date": None,

        "local_import_date": (
            datetime.now().date().isoformat()
        ),

        "source_file_sha256": source_hash,

        "source_file": candidate["source_file"],

        "source_sheet": candidate["sheet_name"],

        "source_dataframe_index": index,

        "source_serving_unit": clean_text(
            row["servings_unit"]
        ),

        "candidate_rank": candidate["candidate_rank"],

        "matching_method": candidate["matching_method"],

        "similarity_score": candidate["similarity_score"],

        "source_row_verified": True,

        "recipe_match_verified": False,

        "nutrition_units_verified": False,

        "serving_size_verified": False,

        "source_license_verified": False,

        "source_authenticity_verified": False,

        "nutrition_verified": False,

        "allergen_verified": False,

        "doctor_approved": False,

        "clinical_use_allowed": False,

        "verification_method": (
            "SOURCE_ROW_ALIGNMENT_ONLY"
        ),

        "verified_by": None,

        "verified_at": None,

        "doctor_reviewed_by": None,

        "doctor_reviewed_at": None,

        "allergen_status": "UNKNOWN",

        "verification_status": "PENDING",

        "doctor_review_status": "PENDING",

        "review_decision": "PENDING",

        "record_status": "STAGED_UNVERIFIED",

        "review_priority": (

            "EXACT_NAME_RECIPE_REVIEW_REQUIRED"

            if exact_match

            else "MANUAL_MATCH_REVIEW_REQUIRED"
        ),

        "missing_nutrient_fields": (

            " | ".join(missing_fields)
        ),

        "nutrition_warning_flags": (

            " | ".join(warnings)
        ),

        "notes": (

            "Source-derived candidate nutrition values. "
            "Recipe equivalence, nutrient basis, "
            "serving size, source authenticity, "
            "license and allergens require verification. "
            "Not approved for patient recommendations."
        )
    })

    return record


# ==========================================================
# 11. PROCESS FILTERED CANDIDATES
# ==========================================================

def process_candidates(

    candidates,
    template_columns,
    original_hashes
):

    records = []

    errors = []

    cache = {}

    seen = set()

    duplicate_count = 0

    print("\nEXTRACTING INDB NUTRITION VALUES...")

    for _, candidate in candidates.iterrows():

        try:

            source_path = resolve_source(

                candidate["source_file"]
            )

            if source_path not in original_hashes:

                original_hashes[source_path] = (

                    file_hash(source_path)
                )

            source = load_source(

                source_path,

                candidate["sheet_name"],

                cache
            )

            row, index = verify_source_row(

                candidate,

                source
            )

            key = (

                candidate["dish_id"],

                str(source_path),

                candidate["sheet_name"],

                index
            )

            if key in seen:

                duplicate_count += 1

                continue

            record = create_record(

                candidate,

                row,

                index,

                template_columns,

                source_path,

                original_hashes[source_path]
            )

            records.append(record)

            seen.add(key)

        except Exception as error:

            errors.append({

                "dish_id": candidate["dish_id"],

                "dish_name": candidate["dish_name"],

                "source_food_name": (

                    candidate["source_food_name"]
                ),

                "source_file": (

                    candidate["source_file"]
                ),

                "source_dataframe_index": (

                    candidate["source_dataframe_index"]
                ),

                "error": str(error)
            })

    return records, errors, duplicate_count


# ==========================================================
# 12. MAIN FUNCTION
# ==========================================================

def main():

    print("=" * 70)

    print(
        "NUTRICARE AI - CORRECTED NUTRITION DATA IMPORT"
    )

    print("=" * 70)

    # ------------------------------------------------------
    # Load and verify inputs
    # ------------------------------------------------------

    (
        candidates,
        original_candidates,
        template_columns

    ) = load_inputs()

    verify_source_selection(candidates)

    original_hashes = {

        CANDIDATE_FILE: file_hash(
            CANDIDATE_FILE
        ),

        ORIGINAL_CANDIDATE_FILE: file_hash(
            ORIGINAL_CANDIDATE_FILE
        ),

        IMPORT_TEMPLATE: file_hash(
            IMPORT_TEMPLATE
        )
    }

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
    # Extract nutrition candidates
    # ------------------------------------------------------

    records, errors, duplicate_count = (

        process_candidates(

            candidates,

            template_columns,

            original_hashes
        )
    )

    error_df = pd.DataFrame(

        errors,

        columns=[

            "dish_id",

            "dish_name",

            "source_food_name",

            "source_file",

            "source_dataframe_index",

            "error"
        ]
    )

    save_csv(

        error_df,

        REPORT_DIR /
        "nutrition_import_errors.csv"
    )

    if not records:

        raise ValueError(

            "No nutrition records extracted. "
            "Review the error report."
        )

    staged = pd.DataFrame(records)

    # ------------------------------------------------------
    # Preserve import template column order
    # ------------------------------------------------------

    extra_columns = [

        column

        for column in staged.columns

        if column not in template_columns
    ]

    staged = staged[

        template_columns + extra_columns
    ]

    # ------------------------------------------------------
    # Safety verification
    # ------------------------------------------------------

    for column in APPROVAL_COLUMNS:

        if staged[column].any():

            raise ValueError(

                f"Unexpected approval flag: {column}"
            )

    if not staged["source_row_verified"].all():

        raise ValueError(

            "Source row verification failed"
        )

    if not staged["nutrition_basis"].eq(
        "UNVERIFIED"
    ).all():

        raise ValueError(

            "Unexpected verified nutrition basis"
        )

    # ------------------------------------------------------
    # Candidate count verification
    # ------------------------------------------------------

    if (

        len(staged)

        + len(errors)

        + duplicate_count

        != len(candidates)
    ):

        raise ValueError(

            "Candidate count verification failed"
        )

    # ------------------------------------------------------
    # Original file integrity verification
    # ------------------------------------------------------

    inputs_unchanged = all(

        path.is_file()

        and file_hash(path) == original_hash

        for path, original_hash

        in original_hashes.items()
    )

    if not inputs_unchanged:

        raise ValueError(

            "Original input files modified"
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

    # ------------------------------------------------------
    # Save previous staging backup
    # ------------------------------------------------------

    backup_file = None

    if OUTPUT_FILE.is_file():

        timestamp = datetime.now().strftime(

            "%Y%m%d_%H%M%S_%f"
        )

        backup_file = (

            REPORT_DIR /

            f"nutrition_staging_backup_{timestamp}.csv"
        )

        backup_file.write_bytes(

            OUTPUT_FILE.read_bytes()
        )

    # ------------------------------------------------------
    # Save corrected staging dataset
    # ------------------------------------------------------

    temporary_file = OUTPUT_FILE.with_suffix(

        ".tmp"
    )

    save_csv(

        staged,

        temporary_file
    )

    temporary_file.replace(

        OUTPUT_FILE
    )

    # ------------------------------------------------------
    # Separate exact and fuzzy candidates
    # ------------------------------------------------------

    exact_mask = (

        staged["matching_method"]

        .str.strip()

        .str.upper()

        .eq("EXACT_NAME")
    )

    exact_candidates = staged.loc[

        exact_mask
    ].copy()

    manual_candidates = staged.loc[

        ~exact_mask
    ].copy()

    save_csv(

        exact_candidates,

        REPORT_DIR /
        "exact_nutrition_candidates.csv"
    )

    save_csv(

        manual_candidates,

        REPORT_DIR /
        "manual_review_candidates.csv"
    )

    # ------------------------------------------------------
    # Missing nutrition report
    # ------------------------------------------------------

    nutrient_columns = [

        *NUTRIENT_MAPPING.values(),

        "saturated_fat_g",

        "free_sugar_g"
    ]

    missing_report = pd.DataFrame({

        "nutrient": nutrient_columns,

        "missing_records": [

            int(staged[column].isna().sum())

            for column in nutrient_columns
        ]
    })

    save_csv(

        missing_report,

        REPORT_DIR /
        "missing_nutrition_values.csv"
    )

    # ------------------------------------------------------
    # Nutrition warning report
    # ------------------------------------------------------

    warning_records = staged.loc[

        staged["nutrition_warning_flags"].ne("")
    ].copy()

    save_csv(

        warning_records,

        REPORT_DIR /
        "nutrition_warning_records.csv"
    )

    # ------------------------------------------------------
    # Candidate coverage
    # ------------------------------------------------------

    coverage = (

        staged.groupby(

            [

                "dish_id",

                "dish_name",

                "cuisine_type"
            ]
        )

        .size()

        .reset_index(

            name="nutrition_candidate_count"
        )
    )

    coverage["nutrition_verified"] = False

    coverage["review_status"] = "PENDING"

    save_csv(

        coverage,

        REPORT_DIR /
        "nutrition_candidate_coverage.csv"
    )

    # ------------------------------------------------------
    # Identify excluded or unstaged dish groups
    # ------------------------------------------------------

    original_ids = set(

        original_candidates["dish_id"]
    )

    staged_ids = set(

        staged["dish_id"]
    )

    missing_ids = original_ids - staged_ids

    source_required = (

        original_candidates.loc[

            original_candidates["dish_id"].isin(
                missing_ids
            ),

            [

                "dish_id",

                "dish_name",

                "cuisine_type"
            ]
        ]

        .drop_duplicates()

        .copy()
    )

    source_required["record_status"] = (

        "SOURCE_OR_EXTRACTION_REVIEW_REQUIRED"
    )

    save_csv(

        source_required,

        REPORT_DIR /
        "unstaged_dish_groups.csv"
    )

    # ------------------------------------------------------
    # Final summary
    # ------------------------------------------------------

    summary = {

        "project": "NutriCare AI",

        "step": "34D_CORRECTED",

        "generated_at": (

            datetime.now()

            .astimezone()

            .isoformat()
        ),

        "source_filtering": "INDB_ONLY",

        "original_candidate_records": (

            len(original_candidates)
        ),

        "input_candidate_records": (

            len(candidates)
        ),

        "excluded_source_candidates": (

            len(original_candidates)
            - len(candidates)
        ),

        "staged_nutrition_records": len(staged),

        "unique_dish_groups": int(

            staged["dish_id"].nunique()
        ),

        "unique_source_food_codes": int(

            staged["source_food_code"].nunique()
        ),

        "exact_name_candidates": len(

            exact_candidates
        ),

        "manual_review_candidates": len(

            manual_candidates
        ),

        "duplicate_candidates_removed": (

            duplicate_count
        ),

        "source_row_verification_passed": (

            len(staged)
        ),

        "nutrition_extraction_errors": len(errors),

        "nutrition_warning_records": len(

            warning_records
        ),

        "previously_matched_groups_unstaged": (

            len(missing_ids)
        ),

        "nutrition_records_verified": 0,

        "verified_recipe_matches": 0,

        "production_imported_records": 0,

        "clinical_food_records_approved": 0,

        "original_input_files_unchanged": (

            inputs_unchanged
        ),

        "previous_staging_backup": (

            str(backup_file)

            if backup_file

            else "NOT REQUIRED"
        ),

        "model_files_checked": len(model_hashes),

        "model_files_unchanged": (

            models_unchanged

            if model_hashes

            else "NOT CHECKED"
        ),

        "model_retraining": False,

        "nutrition_basis_verified": False,

        "source_license_verified": False,

        "source_authenticity_verified": False,

        "automatic_recipe_approval": False,

        "nutrition_verification": "PENDING",

        "allergen_verification": "PENDING",

        "doctor_approval": "PENDING",

        "fresh_independent_holdout": "PENDING",

        "clinical_validation": "PENDING",

        "clinical_deployment": "NOT APPROVED",

        "import_status": (

            "SUCCESS_STAGING_ONLY"

            if not errors

            else "PARTIAL_SUCCESS_REVIEW_ERRORS"
        )
    }

    save_json(

        REPORT_DIR /
        "nutrition_import_summary.json",

        summary
    )

    save_csv(

        pd.DataFrame([summary]),

        REPORT_DIR /
        "nutrition_import_summary.csv"
    )

    # ------------------------------------------------------
    # Display sample nutrition records
    # ------------------------------------------------------

    print("\nSAMPLE NUTRITION STAGING DATA")

    sample_columns = [

        "dish_name",

        "source_food_name",

        "source_food_code",

        "calories_kcal",

        "protein_g",

        "carbs_g",

        "fat_g",

        "fiber_g",

        "saturated_fat_g",

        "sodium_mg",

        "nutrition_verified"
    ]

    print(

        staged[sample_columns]

        .head(10)

        .to_string(index=False)
    )

    print("\nMISSING NUTRIENT VALUES")

    print(

        missing_report.to_string(index=False)
    )

    print("\nUNSTAGED DISH GROUPS")

    if source_required.empty:

        print("None")

    else:

        print(

            source_required.to_string(index=False)
        )

    # ------------------------------------------------------
    # Display final summary
    # ------------------------------------------------------

    print("\n" + "=" * 70)

    print("FINAL NUTRITION DATA IMPORT SUMMARY")

    print("=" * 70)

    for key, value in summary.items():

        label = (

            key.replace("_", " ")

            .capitalize()
        )

        print(

            f"{label}: {value}"
        )

    print("\nStaging dataset:", OUTPUT_FILE)

    print("Reports saved:", REPORT_DIR)

    if errors:

        print(

            "\nWARNING: Extraction errors remain. "
            "Review nutrition_import_errors.csv"
        )

    print("\n" + "=" * 70)

    print(

        "NUTRITION DATA IMPORT STAGING COMPLETED"
    )

    print("=" * 70)

    if errors:

        raise SystemExit(1)


# ==========================================================
# 13. EXECUTE MAIN FUNCTION
# ==========================================================

if __name__ == "__main__":
    main()
