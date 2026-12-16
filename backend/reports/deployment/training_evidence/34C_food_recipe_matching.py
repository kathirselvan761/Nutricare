
from pathlib import Path
from datetime import datetime
import hashlib
import json
import re
import unicodedata

import pandas as pd
from rapidfuzz import fuzz, process


# ==========================================================
# NUTRICARE AI
# STEP 34C - FOOD NAME AND RECIPE MATCHING
# ==========================================================

BASE = Path(__file__).resolve().parent.parent

NUTRITION_DIR = BASE / "data" / "nutrition"

SOURCE_REPORT_DIR = (
    BASE / "reports" / "nutrition" / "source_analysis"
)

REPORT_DIR = (
    BASE / "reports" / "nutrition" / "food_matching"
)

CATALOGUE_FILE = (
    NUTRITION_DIR / "unique_dish_catalogue.csv"
)

SOURCE_FOOD_FILE = (
    SOURCE_REPORT_DIR / "source_food_name_candidates.csv"
)

SOURCE_SUMMARY_FILE = (
    SOURCE_REPORT_DIR / "source_dataset_summary.csv"
)

OUTPUT_FILE = (
    NUTRITION_DIR / "food_recipe_match_candidates.csv"
)

REPORT_DIR.mkdir(parents=True, exist_ok=True)


# ==========================================================
# 1. CONFIGURATION
# ==========================================================

HIGH_THRESHOLD = 90
MEDIUM_THRESHOLD = 75
MINIMUM_THRESHOLD = 60

TOP_MATCHES = 5

# These aliases are search hints only.
# They do not establish recipe equivalence.

FOOD_ALIASES = {
    "idly": "idli",
    "iddli": "idli",
    "dosai": "dosa",
    "dosha": "dosa",
    "chappathi": "chapati",
    "chapathi": "chapati",
    "chappati": "chapati",
    "sambhar": "sambar",
    "sambaar": "sambar",
    "poori": "puri",
    "puri": "puri",
    "upma": "upma",
    "uppuma": "upma",
    "uppittu": "upma",
    "biriyani": "biryani",
    "biriani": "biryani",
    "payasam": "payasam",
    "kheer": "kheer",
    "curd": "yogurt",
    "yoghurt": "yogurt",
    "dhal": "dal",
    "daal": "dal"
}

# Important ingredient and preparation differences.
# These are review flags, not allergen detection.

REVIEW_TERMS = {
    "chicken",
    "mutton",
    "beef",
    "pork",
    "fish",
    "prawn",
    "egg",
    "paneer",
    "milk",
    "butter",
    "ghee",
    "cheese",
    "peanut",
    "cashew",
    "almond",
    "wheat",
    "rice",
    "ragi",
    "millet",
    "sugar",
    "fried",
    "steamed",
    "sweet",
    "salted"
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


def alias_normalize(value):

    value = normalize_name(value)

    words = value.split()

    words = [
        FOOD_ALIASES.get(word, word)
        for word in words
    ]

    return " ".join(words)


def validate_columns(df, required, name):

    missing = set(required) - set(df.columns)

    if missing:

        raise ValueError(
            f"{name} missing columns: {sorted(missing)}"
        )


def true_value(value):

    return str(value).strip().lower() in {
        "true", "1", "yes"
    }


def ingredient_review_flags(name1, name2):

    words1 = set(normalize_name(name1).split())
    words2 = set(normalize_name(name2).split())

    differences = (
        (words1 ^ words2) & REVIEW_TERMS
    )

    return " | ".join(sorted(differences))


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


# ==========================================================
# 3. LOAD INPUT DATASETS
# ==========================================================

def load_inputs():

    required_files = [
        CATALOGUE_FILE,
        SOURCE_FOOD_FILE,
        SOURCE_SUMMARY_FILE
    ]

    for path in required_files:

        if not path.is_file():

            raise FileNotFoundError(
                f"Required file not found: {path}"
            )

    catalogue = pd.read_csv(
        CATALOGUE_FILE,
        dtype=str
    )

    source = pd.read_csv(
        SOURCE_FOOD_FILE,
        dtype=str
    )

    summary = pd.read_csv(
        SOURCE_SUMMARY_FILE,
        dtype=str
    )

    validate_columns(
        catalogue,
        [
            "dish_id",
            "dish_name",
            "cuisine_type"
        ],
        "Food catalogue"
    )

    validate_columns(
        source,
        [
            "source_file",
            "sheet_name",
            "source_dataframe_index",
            "source_food_column",
            "source_food_name"
        ],
        "Source food candidates"
    )

    validate_columns(
        summary,
        [
            "source_file",
            "sheet_name",
            "food_name_columns",
            "nutrition_table_candidate"
        ],
        "Source summary"
    )

    if catalogue["dish_id"].isna().any():

        raise ValueError(
            "Missing dish IDs in catalogue"
        )

    if catalogue["dish_id"].duplicated().any():

        raise ValueError(
            "Duplicate dish IDs in catalogue"
        )

    print("\nINPUT DATASETS")

    print("Catalogue dish groups:", len(catalogue))

    print("Source food records:", len(source))

    print("Source table records:", len(summary))

    return catalogue, source, summary


# ==========================================================
# 4. PREPARE SOURCE FOOD CANDIDATES
# ==========================================================

def prepare_source(source, summary):

    summary = summary.copy()

    summary = summary[
        summary["nutrition_table_candidate"]
        .map(true_value)
    ]

    # Only consider tables identified in Step 34B
    # as possible nutrition tables.

    allowed_columns = set()

    for _, row in summary.iterrows():

        columns = str(
            row["food_name_columns"]
        ).split(" | ")

        for column in columns:

            allowed_columns.add((
                row["source_file"],
                row["sheet_name"],
                column.strip()
            ))

    mask = [

        (
            row["source_file"],
            row["sheet_name"],
            row["source_food_column"]
        ) in allowed_columns

        for _, row in source.iterrows()
    ]

    source = source.loc[mask].copy()

    source["normalized_name"] = (
        source["source_food_name"]
        .apply(normalize_name)
    )

    source["alias_name"] = (
        source["source_food_name"]
        .apply(alias_normalize)
    )

    source = source[
        source["normalized_name"].ne("")
    ]

    source = source.drop_duplicates(
        subset=[
            "source_file",
            "sheet_name",
            "source_dataframe_index",
            "source_food_column"
        ]
    )

    source = source.reset_index(drop=True)

    if source.empty:

        raise ValueError(
            "No eligible nutrition source candidates"
        )

    print("\nSOURCE PREPARATION")

    print("Eligible source records:", len(source))

    print(
        "Unique source food names:",
        source["normalized_name"].nunique()
    )

    return source


# ==========================================================
# 5. BUILD MATCHING INDEXES
# ==========================================================

def build_indexes(source):

    exact_index = {}

    alias_index = {}

    for index, row in source.iterrows():

        exact_index.setdefault(
            row["normalized_name"],
            []
        ).append(index)

        alias_index.setdefault(
            row["alias_name"],
            []
        ).append(index)

    choices = sorted(alias_index.keys())

    return exact_index, alias_index, choices


# ==========================================================
# 6. FIND MATCH CANDIDATES
# ==========================================================

def find_candidates(
    dish_name,
    exact_index,
    alias_index,
    choices
):

    normalized = normalize_name(dish_name)

    alias = alias_normalize(dish_name)

    if not normalized:
        return []

    results = {}

    # Exact normalized name matching.

    for index in exact_index.get(normalized, []):

        results[index] = (
            "EXACT_NAME",
            100.0
        )

    # Alias-based matching.

    for index in alias_index.get(alias, []):

        if index not in results:

            results[index] = (
                "ALIAS_NAME",
                100.0
            )

    # Fuzzy matching.
    # Scores represent string similarity only.

    fuzzy_results = process.extract(
        alias,
        choices,
        scorer=fuzz.WRatio,
        limit=TOP_MATCHES,
        score_cutoff=MINIMUM_THRESHOLD
    )

    for matched_name, score, _ in fuzzy_results:

        for index in alias_index[matched_name]:

            if index not in results:

                results[index] = (
                    "FUZZY_NAME",
                    float(score)
                )

    priority = {
        "EXACT_NAME": 0,
        "ALIAS_NAME": 1,
        "FUZZY_NAME": 2
    }

    ranked = sorted(
        results.items(),
        key=lambda item: (
            priority[item[1][0]],
            -item[1][1],
            item[0]
        )
    )

    # Preserve all exact and alias alternatives.
    # Limit only the additional fuzzy alternatives.

    direct = [
        item for item in ranked
        if item[1][0] != "FUZZY_NAME"
    ]

    fuzzy = [
        item for item in ranked
        if item[1][0] == "FUZZY_NAME"
    ][:TOP_MATCHES]

    return direct + fuzzy


# ==========================================================
# 7. MATCH CLASSIFICATION
# ==========================================================

def classify_match(method, score):

    if method == "EXACT_NAME":
        return "EXACT_CANDIDATE"

    if method == "ALIAS_NAME":
        return "ALIAS_CANDIDATE"

    if score >= HIGH_THRESHOLD:
        return "HIGH_FUZZY_CANDIDATE"

    if score >= MEDIUM_THRESHOLD:
        return "MEDIUM_FUZZY_CANDIDATE"

    return "LOW_FUZZY_CANDIDATE"


# ==========================================================
# 8. MATCH ALL CATALOGUE DISHES
# ==========================================================

def match_catalogue(catalogue, source):

    exact_index, alias_index, choices = (
        build_indexes(source)
    )

    candidates = []

    summaries = []

    print("\nMATCHING FOOD RECIPES...")

    for _, dish in catalogue.iterrows():

        dish_id = dish["dish_id"]

        dish_name = dish["dish_name"]

        matches = find_candidates(
            dish_name,
            exact_index,
            alias_index,
            choices
        )

        dish_candidates = []

        for rank, (index, match) in enumerate(
            matches,
            start=1
        ):

            method, score = match

            row = source.iloc[index]

            flags = ingredient_review_flags(
                dish_name,
                row["source_food_name"]
            )

            record = {

                "dish_id": dish_id,

                "dish_name": dish_name,

                "cuisine_type": dish["cuisine_type"],

                "candidate_rank": rank,

                "source_food_name": (
                    row["source_food_name"]
                ),

                "source_file": row["source_file"],

                "sheet_name": row["sheet_name"],

                "source_dataframe_index": (
                    row["source_dataframe_index"]
                ),

                "source_food_column": (
                    row["source_food_column"]
                ),

                "matching_method": method,

                "similarity_score": round(score, 2),

                "match_category": (
                    classify_match(method, score)
                ),

                "ingredient_difference_flags": flags,

                "ingredient_review_required": True,

                "recipe_match_verified": False,

                "nutrition_units_verified": False,

                "serving_size_verified": False,

                "source_license_verified": False,

                "source_authenticity_verified": False,

                "allergen_verified": False,

                "nutrition_verified": False,

                "doctor_approved": False,

                "clinical_use_allowed": False,

                "review_decision": "PENDING",

                "reviewer_name": "",

                "review_date": "",

                "review_notes": ""
            }

            candidates.append(record)

            dish_candidates.append(record)

        if not dish_candidates:

            summaries.append({

                "dish_id": dish_id,

                "dish_name": dish_name,

                "cuisine_type": dish["cuisine_type"],

                "candidate_count": 0,

                "best_source_food_name": "",

                "best_similarity_score": 0,

                "best_match_category": "UNMATCHED",

                "multiple_direct_candidates": False,

                "review_status": "SOURCE_REQUIRED",

                "nutrition_verified": False
            })

            continue

        best = dish_candidates[0]

        direct_count = sum(
            item["matching_method"] in {
                "EXACT_NAME",
                "ALIAS_NAME"
            }
            for item in dish_candidates
        )

        summaries.append({

            "dish_id": dish_id,

            "dish_name": dish_name,

            "cuisine_type": dish["cuisine_type"],

            "candidate_count": len(dish_candidates),

            "best_source_food_name": (
                best["source_food_name"]
            ),

            "best_similarity_score": (
                best["similarity_score"]
            ),

            "best_match_category": (
                best["match_category"]
            ),

            "multiple_direct_candidates": (
                direct_count > 1
            ),

            "review_status": "PENDING_MANUAL_REVIEW",

            "nutrition_verified": False
        })

    return (
        pd.DataFrame(candidates),
        pd.DataFrame(summaries)
    )


# ==========================================================
# 9. MAIN FUNCTION
# ==========================================================

def main():

    print("=" * 70)

    print(
        "NUTRICARE AI - FOOD NAME AND RECIPE MATCHING"
    )

    print("=" * 70)

    input_files = [
        CATALOGUE_FILE,
        SOURCE_FOOD_FILE,
        SOURCE_SUMMARY_FILE
    ]

    catalogue, source, summary = load_inputs()

    original_hashes = {
        path: file_hash(path)
        for path in input_files
    }

    source = prepare_source(
        source,
        summary
    )

    candidates, dish_summary = match_catalogue(
        catalogue,
        source
    )

    if len(dish_summary) != len(catalogue):

        raise ValueError(
            "Catalogue coverage verification failed"
        )

    if dish_summary["dish_id"].duplicated().any():

        raise ValueError(
            "Duplicate dish summary records"
        )

    if not candidates.empty:

        if candidates["nutrition_verified"].any():

            raise ValueError(
                "Unexpected verified nutrition records"
            )

        if candidates["clinical_use_allowed"].any():

            raise ValueError(
                "Unexpected clinical approval"
            )

    # ------------------------------------------------------
    # Source integrity verification
    # ------------------------------------------------------

    inputs_unchanged = all(
        file_hash(path) == original_hash
        for path, original_hash
        in original_hashes.items()
    )

    if not inputs_unchanged:

        raise ValueError(
            "Original input files were modified"
        )

    # ------------------------------------------------------
    # Save matching reports
    # ------------------------------------------------------

    if candidates.empty:

        candidates = pd.DataFrame(
            columns=[
                "dish_id",
                "dish_name",
                "source_food_name",
                "matching_method",
                "similarity_score",
                "nutrition_verified",
                "review_decision"
            ]
        )

    candidates.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8-sig"
    )

    candidates.to_csv(
        REPORT_DIR / "all_recipe_match_candidates.csv",
        index=False,
        encoding="utf-8-sig"
    )

    dish_summary.to_csv(
        REPORT_DIR / "dish_matching_summary.csv",
        index=False,
        encoding="utf-8-sig"
    )

    unmatched = dish_summary[
        dish_summary["best_match_category"]
        .eq("UNMATCHED")
    ]

    unmatched.to_csv(
        REPORT_DIR / "unmatched_dishes.csv",
        index=False
    )

    candidates.to_csv(
        REPORT_DIR / "recipe_manual_review.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # ------------------------------------------------------
    # Calculate matching statistics
    # ------------------------------------------------------

    categories = (
        dish_summary["best_match_category"]
        .value_counts()
        .to_dict()
    )

    exact_count = int(
        categories.get("EXACT_CANDIDATE", 0)
    )

    alias_count = int(
        categories.get("ALIAS_CANDIDATE", 0)
    )

    high_count = int(
        categories.get("HIGH_FUZZY_CANDIDATE", 0)
    )

    medium_count = int(
        categories.get("MEDIUM_FUZZY_CANDIDATE", 0)
    )

    low_count = int(
        categories.get("LOW_FUZZY_CANDIDATE", 0)
    )

    unmatched_count = len(unmatched)

    total_dishes = len(catalogue)

    matched_count = (
        total_dishes - unmatched_count
    )

    coverage = round(
        matched_count / total_dishes * 100,
        2
    ) if total_dishes else 0

    final_summary = {

        "project": "NutriCare AI",

        "step": "34C",

        "generated_at": (
            datetime.now()
            .astimezone()
            .isoformat()
        ),

        "total_dish_groups": total_dishes,

        "eligible_source_records": len(source),

        "exact_name_candidates": exact_count,

        "alias_name_candidates": alias_count,

        "high_fuzzy_candidates": high_count,

        "medium_fuzzy_candidates": medium_count,

        "low_fuzzy_candidates": low_count,

        "dish_groups_with_candidates": matched_count,

        "unmatched_dish_groups": unmatched_count,

        "candidate_coverage_percentage": coverage,

        "total_candidate_records": len(candidates),

        "multiple_direct_candidate_groups": int(
            dish_summary[
                "multiple_direct_candidates"
            ].sum()
        ),

        "verified_recipe_matches": 0,

        "nutrition_records_imported": 0,

        "nutrition_records_verified": 0,

        "original_input_files_unchanged": (
            inputs_unchanged
        ),

        "automatic_recipe_approval": False,

        "nutrition_verification": "PENDING",

        "allergen_verification": "PENDING",

        "source_license_verification": "PENDING",

        "doctor_approval": "PENDING",

        "fresh_independent_holdout": "PENDING",

        "clinical_validation": "PENDING",

        "clinical_deployment": "NOT APPROVED",

        "matching_status": (
            "SUCCESS"
            if matched_count > 0
            else "NO_MATCH_CANDIDATES"
        )
    }

    save_json(
        REPORT_DIR / "food_matching_summary.json",
        final_summary
    )

    pd.DataFrame([final_summary]).to_csv(
        REPORT_DIR / "food_matching_summary.csv",
        index=False
    )

    # ------------------------------------------------------
    # Final terminal output
    # ------------------------------------------------------

    print("\n" + "=" * 70)

    print("FINAL FOOD RECIPE MATCHING SUMMARY")

    print("=" * 70)

    print("Total dish groups:", total_dishes)

    print("Eligible source records:", len(source))

    print("Exact name candidates:", exact_count)

    print("Alias name candidates:", alias_count)

    print("High fuzzy candidates:", high_count)

    print("Medium fuzzy candidates:", medium_count)

    print("Low fuzzy candidates:", low_count)

    print("Dish groups with candidates:", matched_count)

    print("Unmatched dish groups:", unmatched_count)

    print("Candidate coverage:", coverage, "%")

    print("Total candidate records:", len(candidates))

    print(
        "Multiple direct candidate groups:",
        final_summary["multiple_direct_candidate_groups"]
    )

    print("Verified recipe matches: 0")

    print("Nutrition records imported: 0")

    print("Nutrition records verified: 0")

    print("Original input files unchanged: YES")

    print("Automatic recipe approval: NO")

    print("Model retraining: NO")

    print("Nutrition verification: PENDING")

    print("Allergen verification: PENDING")

    print("Source license verification: PENDING")

    print("Doctor approval: PENDING")

    print("Clinical validation: PENDING")

    print("Clinical deployment: NOT APPROVED")

    print(
        "Matching status:",
        final_summary["matching_status"]
    )

    print("\nCandidate dataset:", OUTPUT_FILE)

    print("Reports saved:", REPORT_DIR)

    print("\n" + "=" * 70)

    print("FOOD RECIPE MATCHING COMPLETED")

    print("=" * 70)


# ==========================================================
# 10. EXECUTE MAIN FUNCTION
# ==========================================================

if __name__ == "__main__":
    main()
