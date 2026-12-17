
from pathlib import Path
from datetime import datetime
import hashlib
import json
import re

import pandas as pd
import numpy as np


# ==========================================================
# NUTRICARE AI
# STEP 34B - NUTRITION SOURCE ANALYSIS
# ==========================================================

BASE = Path(__file__).resolve().parent.parent

SOURCE_DIR = (
    BASE / "data" / "nutrition" / "sources"
)

NUTRITION_DIR = (
    BASE / "data" / "nutrition"
)

REPORT_DIR = (
    BASE / "reports" / "nutrition" / "source_analysis"
)

CATALOGUE_FILE = (
    NUTRITION_DIR / "unique_dish_catalogue.csv"
)

SOURCE_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)


# ==========================================================
# 1. CONFIGURATION
# ==========================================================

SUPPORTED_EXTENSIONS = {
    ".csv",
    ".xlsx",
    ".xls",
    ".tsv"
}

COLUMN_KEYWORDS = {

    "food_name": [
        "food_name",
        "foodname",
        "food_description",
        "recipe_name",
        "recipe",
        "dish_name",
        "dish",
        "ingredient_name",
        "ingredient",
        "food",
        "name"
    ],

    "food_code": [
        "food_code",
        "food_id",
        "recipe_code",
        "recipe_id",
        "ingredient_code"
    ],

    "energy": [
        "energy",
        "calories",
        "calorie",
        "kcal",
        "kilocalories"
    ],

    "protein": [
        "protein"
    ],

    "carbohydrates": [
        "carbohydrate",
        "carbohydrates",
        "carbs"
    ],

    "fat": [
        "total_fat",
        "fat",
        "lipid"
    ],

    "fiber": [
        "fiber",
        "fibre",
        "dietary_fiber",
        "dietary_fibre"
    ],

    "sugar": [
        "sugar",
        "sugars"
    ],

    "added_sugar": [
        "added_sugar"
    ],

    "saturated_fat": [
        "saturated_fat",
        "sfa"
    ],

    "sodium": [
        "sodium",
        "na_mg"
    ],

    "potassium": [
        "potassium",
        "k_mg"
    ],

    "phosphorus": [
        "phosphorus",
        "phosphorous"
    ],

    "calcium": [
        "calcium",
        "ca_mg"
    ],

    "iron": [
        "iron",
        "fe_mg"
    ],

    "glycemic_index": [
        "glycemic_index",
        "glycaemic_index",
        "gi_score"
    ],

    "serving_size": [
        "serving_size",
        "serving_weight",
        "portion_size",
        "portion_weight"
    ],

    "nutrition_basis": [
        "per_100g",
        "per_100_g",
        "per_serving",
        "nutrition_basis"
    ],

    "ingredients": [
        "ingredients",
        "ingredient_list",
        "recipe_ingredients"
    ],

    "allergens": [
        "allergen",
        "allergens",
        "allergy"
    ],

    "food_category": [
        "food_category",
        "food_group",
        "recipe_category",
        "category"
    ]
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


def normalize_column(value):

    value = str(value).strip().lower()

    value = re.sub(
        r"[^a-z0-9]+",
        "_",
        value
    )

    return value.strip("_")


def normalize_food_name(value):

    if pd.isna(value):
        return ""

    value = str(value).strip().lower()

    value = re.sub(
        r"[^a-z0-9\s]",
        " ",
        value
    )

    return " ".join(value.split())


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


def prepare_dataframe(df):

    df = df.copy()

    # Remove completely empty rows and columns.
    # Source files are never modified.

    df = df.dropna(
        axis=0,
        how="all"
    )

    df = df.dropna(
        axis=1,
        how="all"
    )

    return df


# ==========================================================
# 3. DISCOVER SOURCE FILES
# ==========================================================

def discover_source_files():

    print("\nDISCOVERING NUTRITION SOURCE FILES")

    files = sorted([

        path

        for path in SOURCE_DIR.rglob("*")

        if path.is_file()

        and path.suffix.lower()
        in SUPPORTED_EXTENSIONS

        and not path.name.startswith("~$")

    ])

    if not files:

        raise FileNotFoundError(

            "No CSV or Excel files found in:\n"

            f"{SOURCE_DIR}\n"

            "Download and extract the INDB dataset first."
        )

    for index, path in enumerate(
        files,
        start=1
    ):

        print(
            f"{index}. "
            f"{path.relative_to(SOURCE_DIR)}"
        )

        print(
            "   Size:",
            round(
                path.stat().st_size / 1_000_000,
                3
            ),
            "MB"
        )

    print("\nTotal source files:", len(files))

    return files


# ==========================================================
# 4. READ CSV FILE
# ==========================================================

def read_csv_file(path):

    encodings = [

        "utf-8-sig",

        "utf-8",

        "cp1252",

        "latin1"
    ]

    last_error = None

    for encoding in encodings:

        try:

            df = pd.read_csv(

                path,

                encoding=encoding,

                sep=None,

                engine="python"
            )

            return df, encoding

        except Exception as error:

            last_error = error

    raise RuntimeError(

        f"Unable to read {path.name}: "
        f"{last_error}"
    )


# ==========================================================
# 5. READ SOURCE TABLES
# ==========================================================

def read_source_tables(path):

    extension = path.suffix.lower()

    if extension in {".csv", ".tsv"}:

        df, encoding = read_csv_file(path)

        yield "CSV_DATA", df, encoding

    elif extension in {".xlsx", ".xls"}:

        engine = (

            "openpyxl"

            if extension == ".xlsx"

            else "xlrd"
        )

        with pd.ExcelFile(
            path,
            engine=engine
        ) as workbook:

            print(
                "Available sheets:",
                workbook.sheet_names
            )

            for sheet_name in workbook.sheet_names:

                df = pd.read_excel(

                    workbook,

                    sheet_name=sheet_name
                )

                yield sheet_name, df, engine


# ==========================================================
# 6. IDENTIFY NUTRITION COLUMNS
# ==========================================================

def identify_columns(df):

    detected = {}

    for category, keywords in COLUMN_KEYWORDS.items():

        matches = []

        for column in df.columns:

            normalized = normalize_column(column)

            for keyword in keywords:

                pattern = (

                    r"(?:^|_)"

                    + re.escape(keyword)

                    + r"(?:_|$)"
                )

                if re.search(pattern, normalized):

                    matches.append(str(column))

                    break

        detected[category] = list(
            dict.fromkeys(matches)
        )

    return detected


# ==========================================================
# 7. IDENTIFY POSSIBLE NUTRITION BASIS
# ==========================================================

def identify_nutrition_basis(df, source_name):

    text = normalize_column(

        source_name

        + " "

        + " ".join(
            map(str, df.columns)
        )
    )

    per_100g = bool(

        re.search(
            r"(?:per_)?100_?(?:g|gram|grams)(?:_|$)",
            text
        )
    )

    per_serving = bool(

        re.search(
            r"per_serving|per_portion",
            text
        )
    )

    if per_100g and per_serving:

        return "POSSIBLE_MULTIPLE_BASES"

    if per_100g:

        return "POSSIBLE_PER_100G"

    if per_serving:

        return "POSSIBLE_PER_SERVING"

    return "UNKNOWN_REQUIRES_SOURCE_REVIEW"


# ==========================================================
# 8. COLUMN QUALITY ANALYSIS
# ==========================================================

def analyse_columns(df, source_file, sheet_name):

    results = []

    for column in df.columns:

        values = df[column]

        missing = (

            values.isna()

            | values.astype(str).str.strip().eq("")
        )

        sample_values = (

            values[~missing]

            .astype(str)

            .drop_duplicates()

            .head(5)

            .tolist()
        )

        results.append({

            "source_file": source_file,

            "sheet_name": sheet_name,

            "column_name": str(column),

            "normalized_column": (
                normalize_column(column)
            ),

            "data_type": str(values.dtype),

            "total_rows": len(df),

            "missing_values": int(
                missing.sum()
            ),

            "missing_percentage": round(

                missing.mean() * 100,

                2

            ) if len(df) else 0,

            "unique_values": int(
                values.nunique(dropna=True)
            ),

            "sample_values": json.dumps(

                sample_values,

                ensure_ascii=False
            )
        })

    return results


# ==========================================================
# 9. NUTRIENT VALUE ANALYSIS
# ==========================================================

def analyse_nutrients(
    df,
    detected,
    source_file,
    sheet_name
):

    results = []

    excluded_categories = {

        "food_name",

        "food_code",

        "ingredients",

        "allergens",

        "food_category",

        "nutrition_basis"
    }

    for category, columns in detected.items():

        if category in excluded_categories:

            continue

        for column in columns:

            raw = df[column]

            missing = (

                raw.isna()

                | raw.astype(str).str.strip().eq("")
            )

            numeric = pd.to_numeric(

                raw,

                errors="coerce"
            )

            finite = numeric[
                np.isfinite(numeric)
            ]

            invalid = (

                ~missing

                & ~np.isfinite(numeric)
            )

            results.append({

                "source_file": source_file,

                "sheet_name": sheet_name,

                "nutrient_category": category,

                "source_column": column,

                "total_rows": len(df),

                "numeric_values": len(finite),

                "missing_values": int(
                    missing.sum()
                ),

                "invalid_numeric_values": int(
                    invalid.sum()
                ),

                "negative_values": int(
                    finite.lt(0).sum()
                ),

                "zero_values": int(
                    finite.eq(0).sum()
                ),

                "minimum": (

                    float(finite.min())

                    if len(finite)

                    else None
                ),

                "maximum": (

                    float(finite.max())

                    if len(finite)

                    else None
                ),

                "mean": (

                    float(finite.mean())

                    if len(finite)

                    else None
                ),

                "unit_verified": False,

                "nutrition_verified": False
            })

    return results


# ==========================================================
# 10. EXTRACT FOOD NAME CANDIDATES
# ==========================================================

def extract_food_names(
    df,
    detected,
    source_file,
    sheet_name
):

    records = []

    food_columns = detected.get(
        "food_name",
        []
    )

    for column in food_columns:

        for index, value in df[column].items():

            if pd.isna(value):

                continue

            original = str(value).strip()

            normalized = normalize_food_name(
                original
            )

            if not normalized:

                continue

            records.append({

                "source_file": source_file,

                "sheet_name": sheet_name,

                "source_dataframe_index": str(index),

                "source_food_column": column,

                "source_food_name": original,

                "normalized_food_name": normalized,

                "recipe_match_verified": False,

                "nutrition_verified": False
            })

    return records


# ==========================================================
# 11. ANALYSE INDIVIDUAL SOURCE TABLE
# ==========================================================

def analyse_table(
    df,
    source_file,
    sheet_name,
    reader
):

    print("\n" + "-" * 70)

    print("SOURCE FILE:", source_file)

    print("SHEET:", sheet_name)

    original_rows = len(df)

    original_columns = len(df.columns)

    df = prepare_dataframe(df)

    print("Rows:", len(df))

    print("Columns:", len(df.columns))

    print("\nAVAILABLE COLUMNS")

    for index, column in enumerate(
        df.columns,
        start=1
    ):

        print(f"{index}. {column}")

    detected = identify_columns(df)

    basis = identify_nutrition_basis(

        df,

        source_file + " " + sheet_name
    )

    duplicate_rows = int(

        df.duplicated().sum()
    )

    missing_values = int(

        df.isna().sum().sum()
    )

    print("\nPOSSIBLE NUTRITION COLUMNS")

    mapping_records = []

    for category, columns in detected.items():

        if columns:

            print(
                category,
                ":",
                columns
            )

            for column in columns:

                mapping_records.append({

                    "source_file": source_file,

                    "sheet_name": sheet_name,

                    "target_category": category,

                    "source_column": column,

                    "mapping_status": (
                        "CANDIDATE_REQUIRES_REVIEW"
                    )
                })

    nutrient_categories = [

        category

        for category in [

            "energy",

            "protein",

            "carbohydrates",

            "fat",

            "fiber",

            "sodium",

            "potassium",

            "calcium",

            "iron"
        ]

        if detected.get(category)
    ]

    is_candidate = bool(

        detected.get("food_name")

        and len(nutrient_categories) >= 3
    )

    summary = {

        "source_file": source_file,

        "sheet_name": sheet_name,

        "reader": reader,

        "original_rows": original_rows,

        "original_columns": original_columns,

        "analysed_rows": len(df),

        "analysed_columns": len(df.columns),

        "missing_values": missing_values,

        "exact_duplicate_rows": duplicate_rows,

        "food_name_columns": " | ".join(

            detected.get("food_name", [])
        ),

        "nutrient_categories_detected": len(
            nutrient_categories
        ),

        "possible_nutrition_basis": basis,

        "nutrition_table_candidate": is_candidate,

        "nutrition_verified": False,

        "status": (

            "SUCCESS"

            if not df.empty

            else "EMPTY_TABLE"
        )
    }

    print("\nMissing values:", missing_values)

    print("Duplicate rows:", duplicate_rows)

    print("Possible nutrition basis:", basis)

    print("Nutrition table candidate:", is_candidate)

    column_report = analyse_columns(

        df,

        source_file,

        sheet_name
    )

    nutrient_report = analyse_nutrients(

        df,

        detected,

        source_file,

        sheet_name
    )

    food_records = extract_food_names(

        df,

        detected,

        source_file,

        sheet_name
    )

    return (

        summary,

        column_report,

        mapping_records,

        nutrient_report,

        food_records
    )


# ==========================================================
# 12. CHECK EXISTING NUTRICARE FOOD CATALOGUE
# ==========================================================

def check_catalogue(food_candidates):

    print("\nCHECKING NUTRICARE FOOD CATALOGUE")

    if not CATALOGUE_FILE.is_file():

        raise FileNotFoundError(
            CATALOGUE_FILE
        )

    catalogue = pd.read_csv(
        CATALOGUE_FILE
    )

    required = {

        "dish_id",

        "dish_name",

        "cuisine_type"
    }

    missing = required - set(
        catalogue.columns
    )

    if missing:

        raise ValueError(

            f"Catalogue columns missing: {missing}"
        )

    catalogue["normalized_food_name"] = (

        catalogue["dish_name"]

        .apply(normalize_food_name)
    )

    source_names = set(

        food_candidates.get(

            "normalized_food_name",

            pd.Series(dtype=str)
        )
    )

    catalogue["exact_name_candidate"] = (

        catalogue["normalized_food_name"]

        .isin(source_names)

        & catalogue["normalized_food_name"].ne("")
    )

    catalogue["recipe_match_verified"] = False

    catalogue["nutrition_verified"] = False

    catalogue.to_csv(

        REPORT_DIR / "preliminary_food_name_matches.csv",

        index=False
    )

    exact_matches = int(

        catalogue["exact_name_candidate"].sum()
    )

    print("Catalogue dish groups:", len(catalogue))

    print("Exact name candidates:", exact_matches)

    print(

        "Unmatched dish groups:",

        len(catalogue) - exact_matches
    )

    print("Verified recipe matches: 0")

    return len(catalogue), exact_matches


# ==========================================================
# 13. MAIN FUNCTION
# ==========================================================

def main():

    print("=" * 70)

    print(
        "NUTRICARE AI - NUTRITION SOURCE ANALYSIS"
    )

    print("=" * 70)

    source_files = discover_source_files()

    original_hashes = {

        str(path): file_hash(path)

        for path in source_files
    }

    original_catalogue_hash = file_hash(
        CATALOGUE_FILE
    )

    table_summaries = []

    column_reports = []

    mapping_reports = []

    nutrient_reports = []

    food_records = []

    errors = []

    successful_files = set()

    # ------------------------------------------------------
    # Analyse source files
    # ------------------------------------------------------

    for path in source_files:

        relative_name = str(

            path.relative_to(SOURCE_DIR)
        )

        print("\nPROCESSING:", relative_name)

        try:

            for sheet_name, df, reader in (
                read_source_tables(path)
            ):

                try:

                    (

                        summary,

                        columns,

                        mappings,

                        nutrients,

                        foods

                    ) = analyse_table(

                        df,

                        relative_name,

                        sheet_name,

                        reader
                    )

                    table_summaries.append(summary)

                    column_reports.extend(columns)

                    mapping_reports.extend(mappings)

                    nutrient_reports.extend(nutrients)

                    food_records.extend(foods)

                    successful_files.add(relative_name)

                except Exception as error:

                    errors.append({

                        "source_file": relative_name,

                        "sheet_name": sheet_name,

                        "error": str(error)
                    })

                    print("TABLE ERROR:", error)

        except Exception as error:

            errors.append({

                "source_file": relative_name,

                "sheet_name": "",

                "error": str(error)
            })

            print("FILE ERROR:", error)

    # ------------------------------------------------------
    # Create report dataframes
    # ------------------------------------------------------

    summary_df = pd.DataFrame(
        table_summaries
    )

    columns_df = pd.DataFrame(
        column_reports
    )

    mapping_df = pd.DataFrame(
        mapping_reports
    )

    nutrients_df = pd.DataFrame(
        nutrient_reports
    )

    food_df = pd.DataFrame(

        food_records,

        columns=[

            "source_file",

            "sheet_name",

            "source_dataframe_index",

            "source_food_column",

            "source_food_name",

            "normalized_food_name",

            "recipe_match_verified",

            "nutrition_verified"
        ]
    )

    errors_df = pd.DataFrame(

        errors,

        columns=[

            "source_file",

            "sheet_name",

            "error"
        ]
    )

    # ------------------------------------------------------
    # Save reports
    # ------------------------------------------------------

    summary_df.to_csv(

        REPORT_DIR / "source_dataset_summary.csv",

        index=False
    )

    columns_df.to_csv(

        REPORT_DIR / "source_column_analysis.csv",

        index=False
    )

    mapping_df.to_csv(

        REPORT_DIR / "nutrition_column_mapping.csv",

        index=False
    )

    nutrients_df.to_csv(

        REPORT_DIR / "nutrient_value_analysis.csv",

        index=False
    )

    food_df.to_csv(

        REPORT_DIR / "source_food_name_candidates.csv",

        index=False
    )

    errors_df.to_csv(

        REPORT_DIR / "source_analysis_errors.csv",

        index=False
    )

    # ------------------------------------------------------
    # Preliminary catalogue comparison
    # ------------------------------------------------------

    catalogue_count, exact_matches = (

        check_catalogue(food_df)
    )

    # ------------------------------------------------------
    # Source integrity verification
    # ------------------------------------------------------

    source_unchanged = all(

        file_hash(Path(path)) == old_hash

        for path, old_hash

        in original_hashes.items()
    )

    catalogue_unchanged = (

        file_hash(CATALOGUE_FILE)

        == original_catalogue_hash
    )

    if not source_unchanged:

        raise ValueError(

            "Original nutrition source file changed"
        )

    if not catalogue_unchanged:

        raise ValueError(

            "Original food catalogue changed"
        )

    # ------------------------------------------------------
    # Final statistics
    # ------------------------------------------------------

    candidate_tables = sum(

        int(row["nutrition_table_candidate"])

        for row in table_summaries
    )

    unique_source_names = int(

        food_df["normalized_food_name"].nunique()
    )

    if not table_summaries:

        status = "FAILED"

    elif errors:

        status = "COMPLETED_WITH_ERRORS"

    elif candidate_tables == 0:

        status = "NO_NUTRITION_TABLE_IDENTIFIED"

    else:

        status = "SUCCESS"

    summary = {

        "project": "NutriCare AI",

        "step": "34B",

        "generated_at": (

            datetime.now()

            .astimezone()

            .isoformat()
        ),

        "source_files_found": len(source_files),

        "source_files_analysed": len(
            successful_files
        ),

        "source_tables_analysed": len(
            table_summaries
        ),

        "nutrition_table_candidates": (
            candidate_tables
        ),

        "total_source_rows_analysed": sum(

            row["analysed_rows"]

            for row in table_summaries
        ),

        "food_name_candidate_records": len(
            food_df
        ),

        "unique_source_food_names": (
            unique_source_names
        ),

        "column_mapping_candidates": len(
            mapping_reports
        ),

        "nutrient_columns_analysed": len(
            nutrient_reports
        ),

        "nutricare_catalogue_dish_groups": (
            catalogue_count
        ),

        "exact_name_match_candidates": (
            exact_matches
        ),

        "unmatched_dish_groups": (

            catalogue_count - exact_matches
        ),

        "verified_recipe_matches": 0,

        "nutrition_records_imported": 0,

        "newly_verified_nutrition_records": 0,

        "analysis_errors": len(errors),

        "original_source_files_unchanged": (
            source_unchanged
        ),

        "original_catalogue_unchanged": (
            catalogue_unchanged
        ),

        "nutrition_units_verified": False,

        "source_license_verified": False,

        "source_authenticity_verified": False,

        "model_retraining": False,

        "nutrition_verification": "PENDING",

        "allergen_verification": "PENDING",

        "doctor_approval": "PENDING",

        "fresh_independent_holdout": "PENDING",

        "clinical_validation": "PENDING",

        "clinical_deployment": "NOT APPROVED",

        "analysis_status": status
    }

    save_json(

        REPORT_DIR / "source_analysis_summary.json",

        summary
    )

    pd.DataFrame([summary]).to_csv(

        REPORT_DIR / "source_analysis_summary.csv",

        index=False
    )

    report_lines = [

        "NUTRICARE AI",

        "NUTRITION SOURCE ANALYSIS REPORT",

        "=" * 70,

        ""
    ]

    for key, value in summary.items():

        report_lines.append(

            f"{key}: {value}"
        )

    (

        REPORT_DIR / "source_analysis_report.txt"

    ).write_text(

        "\n".join(report_lines),

        encoding="utf-8"
    )

    # ------------------------------------------------------
    # Final terminal output
    # ------------------------------------------------------

    print("\n" + "=" * 70)

    print("FINAL NUTRITION SOURCE ANALYSIS SUMMARY")

    print("=" * 70)

    print("Source files found:", len(source_files))

    print(

        "Source files analysed:",

        len(successful_files)
    )

    print(

        "Source tables analysed:",

        len(table_summaries)
    )

    print(

        "Nutrition table candidates:",

        candidate_tables
    )

    print(

        "Total source rows analysed:",

        summary["total_source_rows_analysed"]
    )

    print("Food name candidate records:", len(food_df))

    print("Unique source food names:", unique_source_names)

    print(

        "Column mapping candidates:",

        len(mapping_reports)
    )

    print(

        "Nutrient columns analysed:",

        len(nutrient_reports)
    )

    print("NutriCare dish groups:", catalogue_count)

    print("Exact name match candidates:", exact_matches)

    print(

        "Unmatched dish groups:",

        catalogue_count - exact_matches
    )

    print("Verified recipe matches: 0")

    print("Nutrition records imported: 0")

    print("Newly verified nutrition records: 0")

    print("Analysis errors:", len(errors))

    print("Original source files unchanged: YES")

    print("Original catalogue unchanged: YES")

    print("Nutrition units verified: NO")

    print("Source license verified: NO")

    print("Source authenticity verified: NO")

    print("Model retraining: NO")

    print("Nutrition verification: PENDING")

    print("Allergen verification: PENDING")

    print("Doctor approval: PENDING")

    print("Clinical validation: PENDING")

    print("Clinical deployment: NOT APPROVED")

    print("Analysis status:", status)

    print("\nReports saved:", REPORT_DIR)

    if errors:

        print("\nERROR DETAILS")

        for error in errors:

            print(error)

    print("\n" + "=" * 70)

    if status == "SUCCESS":

        print("NUTRITION SOURCE ANALYSIS COMPLETED")

    else:

        print("NUTRITION SOURCE ANALYSIS REQUIRES REVIEW")

    print("=" * 70)


# ==========================================================
# 14. EXECUTE MAIN FUNCTION
# ==========================================================

if __name__ == "__main__":

    
    main()
