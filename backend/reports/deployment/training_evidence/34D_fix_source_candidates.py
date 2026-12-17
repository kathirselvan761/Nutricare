
from pathlib import Path
from datetime import datetime
import hashlib
import json
import pandas as pd


# ==========================================================
# NUTRICARE AI
# STEP 34D FIX - SOURCE CANDIDATE FILTERING
# ==========================================================

BASE = Path(__file__).resolve().parent.parent

NUTRITION_DIR = BASE / "data" / "nutrition"

REPORT_DIR = (
    BASE / "reports" / "nutrition" / "source_filtering"
)

INPUT_FILE = (
    NUTRITION_DIR / "food_recipe_match_candidates.csv"
)

OUTPUT_FILE = (
    NUTRITION_DIR / "food_recipe_match_candidates_indb.csv"
)

STAGING_FILE = (
    NUTRITION_DIR / "nutrition_import_staging.csv"
)

REPORT_DIR.mkdir(parents=True, exist_ok=True)


def file_hash(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def main():

    print("=" * 70)
    print("NUTRICARE AI - SOURCE CANDIDATE FILTERING")
    print("=" * 70)

    # ------------------------------------------------------
    # 1. Verify input file
    # ------------------------------------------------------

    if not INPUT_FILE.is_file():

        raise FileNotFoundError(INPUT_FILE)

    original_hash = file_hash(INPUT_FILE)

    candidates = pd.read_csv(
        INPUT_FILE,
        dtype=str,
        keep_default_na=False
    )

    required_columns = [
        "dish_id",
        "dish_name",
        "cuisine_type",
        "source_file",
        "sheet_name",
        "source_food_name",
        "matching_method",
        "similarity_score"
    ]

    missing = (
        set(required_columns)
        - set(candidates.columns)
    )

    if missing:

        raise ValueError(
            f"Missing columns: {sorted(missing)}"
        )

    print("\nORIGINAL DATASET")

    print("Total candidates:", len(candidates))

    print(
        "Unique dish groups:",
        candidates["dish_id"].nunique()
    )

    # ------------------------------------------------------
    # 2. Identify source files
    # ------------------------------------------------------

    candidates["source_filename"] = (
        candidates["source_file"]
        .str.replace("\\", "/", regex=False)
        .str.split("/")
        .str[-1]
    )

    print("\nSOURCE FILE DISTRIBUTION")

    print(
        candidates["source_filename"]
        .value_counts()
        .to_string()
    )

    # ------------------------------------------------------
    # 3. Select INDB nutrition candidates
    # ------------------------------------------------------

    valid_source = (

        candidates["source_filename"]
        .str.casefold()
        .eq("indb.xlsx")

        &

        candidates["sheet_name"]
        .str.strip()
        .eq("Nutrient Data")
    )

    accepted = candidates.loc[
        valid_source
    ].copy()

    excluded = candidates.loc[
        ~valid_source
    ].copy()

    if accepted.empty:

        raise ValueError(
            "No eligible INDB candidates found"
        )

    excluded["exclusion_reason"] = (
        "SOURCE_OUTSIDE_CURRENT_INDB_IMPORT"
    )

    excluded["clinical_use_allowed"] = False

    # ------------------------------------------------------
    # 4. Reset approval flags
    # ------------------------------------------------------

    approval_columns = [
        "recipe_match_verified",
        "nutrition_units_verified",
        "serving_size_verified",
        "source_license_verified",
        "source_authenticity_verified",
        "allergen_verified",
        "nutrition_verified",
        "doctor_approved",
        "clinical_use_allowed"
    ]

    for column in approval_columns:

        accepted[column] = False

    accepted["review_decision"] = "PENDING"

    accepted["ingredient_review_required"] = True

    for column in [
        "reviewer_name",
        "review_date",
        "review_notes"
    ]:

        accepted[column] = ""

    accepted["source_filter_status"] = (
        "ELIGIBLE_FOR_STAGING_ONLY"
    )

    # ------------------------------------------------------
    # 5. Separate exact and non-exact candidates
    # ------------------------------------------------------

    exact_mask = (
        accepted["matching_method"]
        .str.strip()
        .str.upper()
        .eq("EXACT_NAME")
    )

    exact = accepted.loc[
        exact_mask
    ].copy()

    non_exact = accepted.loc[
        ~exact_mask
    ].copy()

    exact["review_priority"] = (
        "EXACT_NAME_RECIPE_REVIEW_REQUIRED"
    )

    non_exact["review_priority"] = (
        "MANUAL_MATCH_REVIEW_REQUIRED"
    )

    # ------------------------------------------------------
    # 6. Identify dish groups losing all candidates
    # ------------------------------------------------------

    original_ids = set(
        candidates["dish_id"]
    )

    accepted_ids = set(
        accepted["dish_id"]
    )

    lost_ids = original_ids - accepted_ids

    lost_groups = (
        candidates.loc[
            candidates["dish_id"].isin(lost_ids),
            [
                "dish_id",
                "dish_name",
                "cuisine_type"
            ]
        ]
        .drop_duplicates()
        .copy()
    )

    lost_groups["record_status"] = (
        "ALTERNATIVE_SOURCE_REQUIRED"
    )

    # ------------------------------------------------------
    # 7. Save filtered dataset and audit reports
    # ------------------------------------------------------

    accepted.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8-sig"
    )

    excluded.to_csv(
        REPORT_DIR / "excluded_source_candidates.csv",
        index=False,
        encoding="utf-8-sig"
    )

    exact.to_csv(
        REPORT_DIR / "exact_name_review.csv",
        index=False,
        encoding="utf-8-sig"
    )

    non_exact.to_csv(
        REPORT_DIR / "non_exact_match_review.csv",
        index=False,
        encoding="utf-8-sig"
    )

    lost_groups.to_csv(
        REPORT_DIR / "source_required_dishes.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # ------------------------------------------------------
    # 8. Coverage report
    # ------------------------------------------------------

    coverage = (
        accepted.groupby(
            [
                "dish_id",
                "dish_name",
                "cuisine_type"
            ]
        )
        .size()
        .reset_index(
            name="candidate_count"
        )
    )

    coverage["nutrition_verified"] = False

    coverage.to_csv(
        REPORT_DIR / "filtered_candidate_coverage.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # ------------------------------------------------------
    # 9. Check existing staging dataset
    # ------------------------------------------------------

    staging_count = None
    staging_groups = None

    if STAGING_FILE.is_file():

        staged = pd.read_csv(
            STAGING_FILE,
            dtype=str,
            keep_default_na=False
        )

        staging_count = len(staged)

        staging_groups = int(
            staged["dish_id"].nunique()
        )

    # ------------------------------------------------------
    # 10. Integrity verification
    # ------------------------------------------------------

    unchanged = (
        file_hash(INPUT_FILE)
        == original_hash
    )

    if not unchanged:

        raise ValueError(
            "Original candidate file modified"
        )

    if len(accepted) + len(excluded) != len(candidates):

        raise ValueError(
            "Candidate count verification failed"
        )

    # ------------------------------------------------------
    # 11. Final summary
    # ------------------------------------------------------

    summary = {

        "project": "NutriCare AI",

        "step": "34D_FIX",

        "generated_at": (
            datetime.now()
            .astimezone()
            .isoformat()
        ),

        "original_candidates": len(candidates),

        "eligible_indb_candidates": len(accepted),

        "excluded_source_candidates": len(excluded),

        "original_dish_groups": len(original_ids),

        "eligible_dish_groups": len(accepted_ids),

        "dish_groups_requiring_alternative_source": (
            len(lost_ids)
        ),

        "exact_name_candidates": len(exact),

        "non_exact_candidates": len(non_exact),

        "existing_staging_records": staging_count,

        "existing_staging_dish_groups": staging_groups,

        "verified_recipe_matches": 0,

        "verified_nutrition_records": 0,

        "clinical_food_records_approved": 0,

        "original_candidate_file_unchanged": unchanged,

        "original_staging_file_modified": False,

        "model_retraining": False,

        "model_files_modified_by_script": False,

        "automatic_recipe_approval": False,

        "nutrition_verification": "PENDING",

        "allergen_verification": "PENDING",

        "source_license_verification": "PENDING",

        "doctor_approval": "PENDING",

        "clinical_validation": "PENDING",

        "clinical_deployment": "NOT APPROVED",

        "filtering_status": "SUCCESS"
    }

    with open(
        REPORT_DIR / "source_filtering_summary.json",
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            summary,
            file,
            indent=4
        )

    pd.DataFrame([summary]).to_csv(
        REPORT_DIR / "source_filtering_summary.csv",
        index=False
    )

    print("\nDISH GROUPS REQUIRING SOURCE")

    if lost_groups.empty:

        print("None")

    else:

        print(
            lost_groups.to_string(index=False)
        )

    print("\n" + "=" * 70)
    print("FINAL SOURCE FILTERING SUMMARY")
    print("=" * 70)

    for key, value in summary.items():

        print(
            f"{key.replace('_', ' ').capitalize()}: "
            f"{value}"
        )

    print("\nFiltered candidates:", OUTPUT_FILE)

    print("Reports saved:", REPORT_DIR)

    print("\n" + "=" * 70)
    print("SOURCE CANDIDATE FILTERING COMPLETED")
    print("=" * 70)


if __name__ == "__main__":
    main()
