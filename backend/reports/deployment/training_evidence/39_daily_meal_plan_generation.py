# ==============================================================
# NUTRICARE AI
# STEP 39 - DAILY MEAL PLAN GENERATION
# ==============================================================
# Research-only prototype.
# No automatic clinical meal prescription.
# Supports the actual STEP 38 research ranking schema.
# ==============================================================

from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import re

import numpy as np
import pandas as pd


# ==============================================================
# 1. PROJECT CONFIGURATION
# ==============================================================

ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = ROOT / "data"
MODELS_DIR = ROOT / "models"

RECOMMENDATION_DIR = DATA_DIR / "recommendations"
PROFILE_DIR = DATA_DIR / "patient_profiles"

OUTPUT_DIR = DATA_DIR / "meal_plans"
REPORT_DIR = ROOT / "reports" / "meal_plans"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

RANKING_FILE = (
    RECOMMENDATION_DIR / "research_food_ranking.csv"
)

ELIGIBLE_FILE = (
    RECOMMENDATION_DIR / "eligible_foods.csv"
)

BLOCKED_FILE = (
    RECOMMENDATION_DIR / "blocked_foods.csv"
)

CLINICAL_FILE = (
    RECOMMENDATION_DIR /
    "clinical_food_recommendations.csv"
)

PROFILE_FILE = (
    PROFILE_DIR / "demo_patient_profile.json"
)

RESPONSE_FILE = (
    RECOMMENDATION_DIR /
    "patient_recommendation_response.json"
)

RESEARCH_OUTPUT = (
    OUTPUT_DIR / "research_daily_meal_plan.csv"
)

CLINICAL_OUTPUT = (
    OUTPUT_DIR / "clinical_daily_meal_plan.csv"
)

PATIENT_OUTPUT = (
    OUTPUT_DIR / "patient_daily_meal_plan.json"
)

SUMMARY_FILE = (
    REPORT_DIR / "daily_meal_plan_summary.json"
)

TEST_REPORT = (
    REPORT_DIR / "validation_tests.csv"
)

RANKING_AUDIT_FILE = (
    REPORT_DIR / "research_ranking_audit.csv"
)

TIMESTAMP = datetime.now(
    timezone.utc
).isoformat()


# ==============================================================
# 2. MEAL SCHEDULE CONFIGURATION
# ==============================================================

MEAL_SLOTS = [
    {
        "slot_id": 1,
        "meal_category": "breakfast",
        "meal_name": "Breakfast"
    },
    {
        "slot_id": 2,
        "meal_category": "morning_snack",
        "meal_name": "Morning Snack"
    },
    {
        "slot_id": 3,
        "meal_category": "lunch",
        "meal_name": "Lunch"
    },
    {
        "slot_id": 4,
        "meal_category": "evening_snack",
        "meal_name": "Evening Snack"
    },
    {
        "slot_id": 5,
        "meal_category": "dinner",
        "meal_name": "Dinner"
    },
    {
        "slot_id": 6,
        "meal_category": "optional_snack",
        "meal_name": "Optional Snack"
    }
]

PLAN_COLUMNS = [
    "patient_id",
    "slot_id",
    "meal_category",
    "meal_name",
    "dish_id",
    "dish_name",
    "ranking_score",
    "serving_size_g",
    "calories_kcal",
    "protein_g",
    "carbs_g",
    "fat_g",
    "fiber_g",
    "nutrition_verified",
    "allergen_verified",
    "doctor_approved",
    "clinical_use_allowed",
    "status",
    "reason"
]


# ==============================================================
# 3. UTILITY FUNCTIONS
# ==============================================================

def heading(title):

    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


def normalize_text(value):

    if value is None:
        return ""

    if pd.isna(value):
        return ""

    value = str(value).strip().lower()

    value = re.sub(
        r"\s+",
        " ",
        value
    )

    return value


def find_column(df, candidates):

    columns = {
        str(column).strip().lower(): column
        for column in df.columns
    }

    for candidate in candidates:

        key = candidate.strip().lower()

        if key in columns:
            return columns[key]

    return None


def safe_bool(value):

    if value is None:
        return False

    if pd.isna(value):
        return False

    return str(value).strip().lower() in {
        "true",
        "1",
        "yes"
    }


def read_csv_required(path):

    if not path.exists():

        raise FileNotFoundError(
            f"Required CSV file missing: {path}"
        )

    try:

        return pd.read_csv(
            path,
            low_memory=False
        )

    except pd.errors.EmptyDataError:

        return pd.DataFrame()


def read_json_required(path):

    if not path.exists():

        raise FileNotFoundError(
            f"Required JSON file missing: {path}"
        )

    with open(
        path,
        "r",
        encoding="utf-8-sig"
    ) as file:

        data = json.load(file)

    if not isinstance(data, dict):

        raise ValueError(
            f"Expected JSON object: {path}"
        )

    return data


def save_json(data, path):

    with open(
        path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            data,
            file,
            indent=4,
            ensure_ascii=False,
            allow_nan=False
        )


def file_hash(path):

    sha = hashlib.sha256()

    with open(path, "rb") as file:

        for chunk in iter(
            lambda: file.read(1024 * 1024),
            b""
        ):

            sha.update(chunk)

    return sha.hexdigest()


def snapshot_files(paths):

    result = {}

    for path in paths:

        path = Path(path)

        if path.is_file():

            result[str(path)] = file_hash(path)

    return result


def get_model_files():

    if not MODELS_DIR.exists():
        return []

    return sorted(
        MODELS_DIR.rglob("*.joblib")
    )


# ==============================================================
# 4. PATIENT PROFILE IDENTIFICATION
# ==============================================================

def extract_patient_id(profile):

    identity_keys = [
        "patient_id",
        "user_id",
        "profile_id"
    ]

    for key in identity_keys:

        value = profile.get(key)

        if isinstance(value, (str, int)):

            value = str(value).strip()

            if value:
                return value

    nested_sections = [
        "patient",
        "profile",
        "patient_profile",
        "patient_information",
        "basic_information",
        "basic_info",
        "personal_information",
        "identity"
    ]

    for section in nested_sections:

        nested = profile.get(section)

        if not isinstance(nested, dict):
            continue

        for key in identity_keys:

            value = nested.get(key)

            if isinstance(value, (str, int)):

                value = str(value).strip()

                if value:
                    return value

    return None


# ==============================================================
# 5. RESEARCH RANKING SCHEMA HANDLING
# ==============================================================

def prepare_ranking(df, patient_id):

    output_columns = [
        "research_user_id",
        "dish_id",
        "dish_name",
        "meal_category",
        "ranking_score",
        "source_rank",
        "is_synthetic",
        "clinical_use_allowed",
        "mapping_available"
    ]

    metadata = {
        "input_rows": int(len(df)),
        "valid_rows": 0,
        "invalid_rows": 0,
        "dish_id_column": None,
        "dish_name_column": None,
        "meal_column": None,
        "score_column": None,
        "identity_column": None,
        "research_identity_matched": False,
        "patient_identity_verified": False,
        "meal_mapping_available": False,
        "ranking_status": "PENDING"
    }

    if df.empty:

        metadata["ranking_status"] = (
            "EMPTY_RESEARCH_RANKING"
        )

        return (
            pd.DataFrame(columns=output_columns),
            metadata
        )

    id_column = find_column(
        df,
        ["dish_id", "food_id"]
    )

    name_column = find_column(
        df,
        [
            "dish_name",
            "normalized_dish_name",
            "food_name"
        ]
    )

    meal_column = find_column(
        df,
        [
            "meal_category",
            "meal_occasions",
            "meal_occasion",
            "meal_type",
            "occasion"
        ]
    )

    score_column = find_column(
        df,
        [
            "mean_ordering_probability",
            "ordering_probability",
            "predicted_order_probability",
            "ranking_score",
            "research_score",
            "ml_score"
        ]
    )

    identity_column = find_column(
        df,
        [
            "research_user_id",
            "patient_id",
            "user_id"
        ]
    )

    rank_column = find_column(
        df,
        ["rank", "source_rank"]
    )

    synthetic_column = find_column(
        df,
        ["is_synthetic"]
    )

    metadata.update({
        "dish_id_column": id_column,
        "dish_name_column": name_column,
        "meal_column": meal_column,
        "score_column": score_column,
        "identity_column": identity_column
    })

    print("Dish ID column:", id_column)
    print("Dish name column:", name_column)
    print("Meal category column:", meal_column)
    print("Ranking score column:", score_column)
    print("Identity column:", identity_column)

    if name_column is None:

        raise ValueError(
            "Research food name column missing."
        )

    if score_column is None:

        raise ValueError(
            "Research ranking score column missing."
        )

    working = df.copy()

    result = pd.DataFrame(
        index=working.index
    )

    # Preserve research identity.
    # A matching ID is not proof of patient identity.

    if identity_column is not None:

        result["research_user_id"] = (
            working[identity_column]
            .astype("string")
            .str.strip()
        )

        if patient_id is not None:

            metadata["research_identity_matched"] = (
                bool(
                    result["research_user_id"]
                    .eq(str(patient_id))
                    .fillna(False)
                    .any()
                )
            )

    else:

        result["research_user_id"] = pd.NA

    # Never manufacture missing dish identifiers.

    if id_column is not None:

        result["dish_id"] = (
            working[id_column]
            .astype("string")
            .str.strip()
        )

    else:

        result["dish_id"] = pd.NA

    result["dish_name"] = (
        working[name_column]
        .astype("string")
        .str.strip()
    )

    # Never manufacture meal categories.

    if meal_column is not None:

        result["meal_category"] = (
            working[meal_column]
            .astype("string")
            .str.strip()
        )

    else:

        result["meal_category"] = pd.NA

    result["ranking_score"] = pd.to_numeric(
        working[score_column],
        errors="coerce"
    )

    if rank_column is not None:

        result["source_rank"] = pd.to_numeric(
            working[rank_column],
            errors="coerce"
        )

    else:

        result["source_rank"] = pd.NA

    if synthetic_column is not None:

        result["is_synthetic"] = (
            working[synthetic_column]
            .apply(safe_bool)
        )

    else:

        result["is_synthetic"] = pd.NA

    # Research rankings are not clinical approvals.

    result["clinical_use_allowed"] = False

    valid_names = (
        result["dish_name"].notna()
        & result["dish_name"].ne("").fillna(False)
    )

    valid_scores = (
        result["ranking_score"].notna()
        & np.isfinite(result["ranking_score"])
        & result["ranking_score"].between(0, 1)
    )

    valid = valid_names & valid_scores

    metadata["invalid_rows"] = int(
        (~valid).sum()
    )

    result = result.loc[valid].copy()

    result["mapping_available"] = (
        result["dish_id"].notna()
        & result["dish_id"].ne("").fillna(False)
        & result["meal_category"].notna()
        & result["meal_category"].ne("").fillna(False)
    )

    result = result.sort_values(
        "ranking_score",
        ascending=False,
        kind="stable"
    ).reset_index(drop=True)

    metadata["valid_rows"] = int(len(result))

    metadata["meal_mapping_available"] = bool(
        result["mapping_available"].any()
    )

    if result.empty:

        metadata["ranking_status"] = (
            "NO_VALID_RANKING_ROWS"
        )

    elif not metadata["meal_mapping_available"]:

        metadata["ranking_status"] = (
            "BLOCKED_PENDING_FOOD_MAPPING"
        )

    else:

        metadata["ranking_status"] = (
            "RESEARCH_RANKING_AVAILABLE"
        )

    return result[output_columns], metadata


# ==============================================================
# 6. CLINICAL SAFETY GATE
# ==============================================================

def evaluate_safety_gate(
    eligible_df,
    clinical_df,
    ranking_metadata,
    patient_id
):

    blockers = []

    if patient_id is None:

        blockers.append(
            "PATIENT_IDENTITY_UNAVAILABLE"
        )

    if eligible_df.empty:

        blockers.append(
            "NO_ELIGIBLE_FOODS"
        )

    if clinical_df.empty:

        blockers.append(
            "NO_APPROVED_CLINICAL_RECOMMENDATIONS"
        )

    if not ranking_metadata[
        "meal_mapping_available"
    ]:

        blockers.append(
            "FOOD_MEAL_MAPPING_PENDING"
        )

    blockers.extend([
        "PATIENT_IDENTITY_VERIFICATION_PENDING",
        "NUTRITION_VERIFICATION_PENDING",
        "ALLERGEN_VERIFICATION_PENDING",
        "CLINICAL_RULE_VALIDATION_PENDING",
        "DOCTOR_APPROVAL_PENDING",
        "FRESH_INDEPENDENT_HOLDOUT_PENDING",
        "CLINICAL_VALIDATION_PENDING"
    ])

    return {
        "clinical_generation_allowed": False,
        "clinical_deployment_approved": False,
        "status": "BLOCKED_PENDING_VERIFICATION",
        "blockers": blockers
    }


# ==============================================================
# 7. EMPTY RESEARCH MEAL SCHEDULE
# ==============================================================

def generate_research_plan(
    patient_id,
    ranking_metadata,
    safety_gate
):

    rows = []

    if not ranking_metadata[
        "meal_mapping_available"
    ]:

        reason = (
            "Verified dish-to-meal mapping "
            "is unavailable."
        )

    else:

        reason = (
            "Nutrition, allergen and clinical "
            "verification are pending."
        )

    for slot in MEAL_SLOTS:

        row = {
            "patient_id": patient_id,
            "slot_id": slot["slot_id"],
            "meal_category": slot["meal_category"],
            "meal_name": slot["meal_name"],
            "dish_id": None,
            "dish_name": None,
            "ranking_score": None,
            "serving_size_g": None,
            "calories_kcal": None,
            "protein_g": None,
            "carbs_g": None,
            "fat_g": None,
            "fiber_g": None,
            "nutrition_verified": False,
            "allergen_verified": False,
            "doctor_approved": False,
            "clinical_use_allowed": False,
            "status": "UNFILLED",
            "reason": reason
        }

        rows.append(row)

    return pd.DataFrame(
        rows,
        columns=PLAN_COLUMNS
    )


# ==============================================================
# 8. CLINICAL MEAL PLAN
# ==============================================================

def generate_clinical_plan():

    # Fail-closed implementation.
    # No unverified food is promoted to a clinical plan.

    return pd.DataFrame(
        columns=PLAN_COLUMNS
    )


# ==============================================================
# 9. NUTRITION SUMMARY
# ==============================================================

def calculate_nutrition_summary(plan):

    selected = plan[
        plan["dish_id"].notna()
    ]

    if selected.empty:

        return {
            "selected_foods": 0,
            "nutrition_totals_available": False,
            "total_calories_kcal": None,
            "total_protein_g": None,
            "total_carbs_g": None,
            "total_fat_g": None,
            "total_fiber_g": None,
            "daily_targets_prescribed": False,
            "status": "NOT_CALCULATED"
        }

    # No clinical nutrient totals are calculated
    # from unverified research candidates.

    return {
        "selected_foods": int(len(selected)),
        "nutrition_totals_available": False,
        "total_calories_kcal": None,
        "total_protein_g": None,
        "total_carbs_g": None,
        "total_fat_g": None,
        "total_fiber_g": None,
        "daily_targets_prescribed": False,
        "status": "BLOCKED_PENDING_VERIFICATION"
    }


# ==============================================================
# 10. PATIENT RESPONSE
# ==============================================================

def build_patient_response(
    patient_id,
    safety_gate,
    nutrition_summary
):

    return {
        "project": "NutriCare AI",
        "module": "daily_meal_plan_generation",
        "generated_at": TIMESTAMP,
        "patient_id": patient_id,
        "mode": "RESEARCH_PROTOTYPE",
        "success": True,
        "meal_plan_generated": False,
        "patient_meal_plan_generated": False,
        "meal_plan_status": safety_gate["status"],
        "meal_plan": [],
        "recommended_foods": [],
        "nutrition_summary": nutrition_summary,
        "nutrition_verification": "PENDING",
        "allergen_verification": "PENDING",
        "doctor_approval": "PENDING",
        "clinical_validation": "PENDING",
        "fresh_independent_holdout": "PENDING",
        "clinical_use_allowed": False,
        "clinical_deployment": "NOT_APPROVED",
        "blockers": safety_gate["blockers"],
        "message": (
            "Your personalized meal plan is not "
            "available yet. Food nutrition, allergy "
            "safety and clinical suitability require "
            "qualified review."
        ),
        "disclaimer": (
            "This research prototype does not "
            "provide medical diagnosis or "
            "clinical diet prescriptions."
        )
    }


# ==============================================================
# 11. VALIDATION TESTS
# ==============================================================

def run_validation_tests(
    ranking,
    ranking_metadata,
    research_plan,
    clinical_plan,
    patient_response,
    safety_gate,
    nutrition_summary,
    input_unchanged,
    models_unchanged,
    model_count
):

    tests = []

    def check(name, condition):

        passed = bool(condition)

        tests.append({
            "test_name": name,
            "status": (
                "PASS" if passed else "FAIL"
            )
        })

        print(
            f"{name}: "
            f"{'PASS' if passed else 'FAIL'}"
        )

    # Test 1
    check(
        "Ranking schema supported",
        "ranking_score" in ranking.columns
    )

    # Test 2
    check(
        "Valid ranking probability range",
        ranking["ranking_score"]
        .between(0, 1)
        .all()
    )

    # Test 3
    check(
        "Research rankings not clinically approved",
        not ranking["clinical_use_allowed"].any()
    )

    # Test 4
    check(
        "Missing dish IDs not fabricated",
        (
            ranking["dish_id"].isna().all()
            if ranking_metadata["dish_id_column"] is None
            else True
        )
    )

    # Test 5
    check(
        "Missing meal categories not fabricated",
        (
            ranking["meal_category"].isna().all()
            if ranking_metadata["meal_column"] is None
            else True
        )
    )

    # Test 6
    check(
        "Research identity not promoted to patient identity",
        not ranking_metadata[
            "patient_identity_verified"
        ]
    )

    # Test 7
    check(
        "Meal schedule slot count",
        len(research_plan) == len(MEAL_SLOTS)
    )

    # Test 8
    check(
        "Meal slot identifiers unique",
        research_plan["slot_id"].is_unique
    )

    # Test 9
    check(
        "No unverified food assigned",
        research_plan["dish_id"].isna().all()
    )

    # Test 10
    check(
        "All research slots unfilled",
        research_plan["status"].eq("UNFILLED").all()
    )

    # Test 11
    check(
        "Clinical meal plan empty",
        clinical_plan.empty
    )

    # Test 12
    check(
        "Clinical generation blocked",
        not safety_gate[
            "clinical_generation_allowed"
        ]
    )

    # Test 13
    check(
        "Clinical deployment blocked",
        not safety_gate[
            "clinical_deployment_approved"
        ]
    )

    # Test 14
    check(
        "No patient meal prescription",
        not patient_response[
            "meal_plan_generated"
        ]
    )

    # Test 15
    check(
        "No patient-facing research foods",
        patient_response["recommended_foods"] == []
    )

    # Test 16
    check(
        "No unverified calorie calculation",
        nutrition_summary[
            "total_calories_kcal"
        ] is None
    )

    # Test 17
    check(
        "No automatic nutrition targets",
        not nutrition_summary[
            "daily_targets_prescribed"
        ]
    )

    # Test 18
    check(
        "Doctor approval remains pending",
        patient_response[
            "doctor_approval"
        ] == "PENDING"
    )

    # Test 19
    check(
        "Original input files unchanged",
        input_unchanged
    )

    # Test 20
    check(
        "Model files present and unchanged",
        model_count > 0 and models_unchanged
    )

    # Test 21
    check(
        "Patient response JSON serializable",
        isinstance(
            json.dumps(
                patient_response,
                allow_nan=False
            ),
            str
        )
    )

    return pd.DataFrame(tests)


# ==============================================================
# 12. MAIN EXECUTION
# ==============================================================

def main():

    heading(
        "NUTRICARE AI - DAILY MEAL PLAN GENERATION"
    )

    print("Project root:", ROOT)
    print("Execution mode: RESEARCH PROTOTYPE")

    # ----------------------------------------------------------
    # Verify input files
    # ----------------------------------------------------------

    heading("VERIFYING INPUT FILES")

    required_files = [
        RANKING_FILE,
        ELIGIBLE_FILE,
        BLOCKED_FILE,
        CLINICAL_FILE,
        PROFILE_FILE
    ]

    for path in required_files:

        if not path.exists():

            raise FileNotFoundError(
                f"Missing required input: {path}"
            )

        print(path.name, ": FOUND")

    protected_files = required_files.copy()

    if RESPONSE_FILE.exists():

        protected_files.append(
            RESPONSE_FILE
        )

    input_snapshot_before = snapshot_files(
        protected_files
    )

    model_files = get_model_files()

    model_snapshot_before = snapshot_files(
        model_files
    )

    print(
        "Model files found:",
        len(model_files)
    )

    # ----------------------------------------------------------
    # Load patient profile
    # ----------------------------------------------------------

    heading("LOADING PATIENT PROFILE")

    profile = read_json_required(
        PROFILE_FILE
    )

    patient_id = extract_patient_id(
        profile
    )

    print(
        "Patient profile ID:",
        patient_id
    )

    if patient_id is None:

        print(
            "WARNING: Patient ID unavailable. "
            "Clinical generation remains blocked."
        )

    # ----------------------------------------------------------
    # Load recommendation data
    # ----------------------------------------------------------

    heading("LOADING RECOMMENDATION DATA")

    ranking_df = read_csv_required(
        RANKING_FILE
    )

    eligible_df = read_csv_required(
        ELIGIBLE_FILE
    )

    blocked_df = read_csv_required(
        BLOCKED_FILE
    )

    clinical_df = read_csv_required(
        CLINICAL_FILE
    )

    print(
        "Research ranking rows:",
        len(ranking_df)
    )

    print(
        "Eligible food rows:",
        len(eligible_df)
    )

    print(
        "Blocked food rows:",
        len(blocked_df)
    )

    print(
        "Upstream clinical food rows:",
        len(clinical_df)
    )

    # ----------------------------------------------------------
    # Prepare research ranking
    # ----------------------------------------------------------

    heading("PREPARING RESEARCH RANKING")

    ranking, ranking_metadata = prepare_ranking(
        ranking_df,
        patient_id
    )

    print(
        "Valid ranking rows:",
        len(ranking)
    )

    print(
        "Invalid ranking rows:",
        ranking_metadata["invalid_rows"]
    )

    print(
        "Meal mapping available:",
        ranking_metadata[
            "meal_mapping_available"
        ]
    )

    print(
        "Research identity matched:",
        ranking_metadata[
            "research_identity_matched"
        ]
    )

    print(
        "Ranking status:",
        ranking_metadata[
            "ranking_status"
        ]
    )

    if not ranking_metadata[
        "meal_mapping_available"
    ]:

        print(
            "WARNING: Dish ID or meal "
            "category mapping unavailable."
        )

        print(
            "Research rankings preserved."
        )

        print(
            "No fake food mapping generated."
        )

    # ----------------------------------------------------------
    # Evaluate clinical safety gate
    # ----------------------------------------------------------

    heading("EVALUATING CLINICAL SAFETY GATE")

    safety_gate = evaluate_safety_gate(
        eligible_df,
        clinical_df,
        ranking_metadata,
        patient_id
    )

    for blocker in safety_gate["blockers"]:

        print("BLOCKER:", blocker)

    print(
        "Clinical generation allowed:",
        safety_gate[
            "clinical_generation_allowed"
        ]
    )

    # ----------------------------------------------------------
    # Generate meal schedule
    # ----------------------------------------------------------

    heading("GENERATING RESEARCH MEAL SCHEDULE")

    research_plan = generate_research_plan(
        patient_id,
        ranking_metadata,
        safety_gate
    )

    print(
        research_plan[
            [
                "slot_id",
                "meal_name",
                "status"
            ]
        ].to_string(index=False)
    )

    selected_count = int(
        research_plan["dish_id"].notna().sum()
    )

    unfilled_count = int(
        research_plan["status"]
        .eq("UNFILLED")
        .sum()
    )

    # ----------------------------------------------------------
    # Clinical meal plan
    # ----------------------------------------------------------

    heading("GENERATING CLINICAL MEAL PLAN")

    clinical_plan = generate_clinical_plan()

    print(
        "Clinical meal plan rows:",
        len(clinical_plan)
    )

    print(
        "Patient meal plan generated: False"
    )

    # ----------------------------------------------------------
    # Nutrition summary
    # ----------------------------------------------------------

    heading("CALCULATING NUTRITION SUMMARY")

    nutrition_summary = (
        calculate_nutrition_summary(
            research_plan
        )
    )

    print(
        "Nutrition totals available:",
        nutrition_summary[
            "nutrition_totals_available"
        ]
    )

    print(
        "Nutrition calculation status:",
        nutrition_summary["status"]
    )

    # ----------------------------------------------------------
    # Patient response
    # ----------------------------------------------------------

    heading("PREPARING PATIENT RESPONSE")

    patient_response = build_patient_response(
        patient_id,
        safety_gate,
        nutrition_summary
    )

    print(
        "Patient response prepared."
    )

    # ----------------------------------------------------------
    # Integrity verification
    # ----------------------------------------------------------

    heading("VERIFYING FILE INTEGRITY")

    input_snapshot_after = snapshot_files(
        protected_files
    )

    model_snapshot_after = snapshot_files(
        get_model_files()
    )

    input_unchanged = (
        input_snapshot_before
        == input_snapshot_after
    )

    models_unchanged = (
        model_snapshot_before
        == model_snapshot_after
    )

    print(
        "Original input files unchanged:",
        input_unchanged
    )

    print(
        "Model files unchanged:",
        models_unchanged
    )

    # ----------------------------------------------------------
    # Validation tests
    # ----------------------------------------------------------

    heading("RUNNING VALIDATION TESTS")

    validation_df = run_validation_tests(
        ranking,
        ranking_metadata,
        research_plan,
        clinical_plan,
        patient_response,
        safety_gate,
        nutrition_summary,
        input_unchanged,
        models_unchanged,
        len(model_files)
    )

    total_tests = int(
        len(validation_df)
    )

    passed_tests = int(
        validation_df["status"]
        .eq("PASS")
        .sum()
    )

    failed_tests = int(
        validation_df["status"]
        .eq("FAIL")
        .sum()
    )

    validation_df.to_csv(
        TEST_REPORT,
        index=False
    )

    if failed_tests > 0:

        raise RuntimeError(
            f"{failed_tests} validation tests failed. "
            "Meal plan outputs were not updated. "
            f"Review: {TEST_REPORT}"
        )

    # ----------------------------------------------------------
    # Save outputs
    # ----------------------------------------------------------

    heading("SAVING MEAL PLAN OUTPUTS")

    ranking.to_csv(
        RANKING_AUDIT_FILE,
        index=False
    )

    research_plan.to_csv(
        RESEARCH_OUTPUT,
        index=False
    )

    clinical_plan.to_csv(
        CLINICAL_OUTPUT,
        index=False
    )

    save_json(
        patient_response,
        PATIENT_OUTPUT
    )

    # ----------------------------------------------------------
    # Final summary
    # ----------------------------------------------------------

    summary = {
        "project": "NutriCare AI",
        "step": 39,
        "module": "daily_meal_plan_generation",
        "generated_at": TIMESTAMP,
        "patient_id": patient_id,
        "research_ranking_rows": int(
            len(ranking_df)
        ),
        "valid_research_ranking_rows": int(
            len(ranking)
        ),
        "eligible_food_rows": int(
            len(eligible_df)
        ),
        "blocked_food_rows": int(
            len(blocked_df)
        ),
        "upstream_clinical_food_rows": int(
            len(clinical_df)
        ),
        "meal_schedule_slots": int(
            len(research_plan)
        ),
        "selected_research_candidates": (
            selected_count
        ),
        "unfilled_slots": unfilled_count,
        "clinical_meal_plan_rows": int(
            len(clinical_plan)
        ),
        "patient_meal_plan_generated": False,
        "ranking_metadata": ranking_metadata,
        "safety_gate": safety_gate,
        "nutrition_summary": nutrition_summary,
        "validation_tests": total_tests,
        "validation_tests_passed": passed_tests,
        "validation_tests_failed": failed_tests,
        "model_files_checked": len(model_files),
        "original_input_files_unchanged": (
            input_unchanged
        ),
        "model_files_unchanged": models_unchanged,
        "model_retraining": False,
        "hyperparameter_tuning": False,
        "test_data_used_by_step39": False,
        "automatic_diagnosis": False,
        "automatic_calorie_prescription": False,
        "nutrition_verification": "PENDING",
        "allergen_verification": "PENDING",
        "doctor_approval": "PENDING",
        "fresh_independent_holdout": "PENDING",
        "clinical_validation": "PENDING",
        "clinical_deployment": "NOT_APPROVED",
        "patient_meal_plan_status": (
            safety_gate["status"]
        ),
        "engine_status": "SUCCESS"
    }

    save_json(
        summary,
        SUMMARY_FILE
    )

    heading(
        "FINAL DAILY MEAL PLAN GENERATION SUMMARY"
    )

    print(
        "Research ranking rows:",
        len(ranking_df)
    )

    print(
        "Valid research ranking rows:",
        len(ranking)
    )

    print(
        "Eligible food rows:",
        len(eligible_df)
    )

    print(
        "Blocked food rows:",
        len(blocked_df)
    )

    print(
        "Meal schedule slots:",
        len(research_plan)
    )

    print(
        "Selected research candidates:",
        selected_count
    )

    print(
        "Unfilled slots:",
        unfilled_count
    )

    print(
        "Clinical meal plan rows:",
        len(clinical_plan)
    )

    print(
        "Validation tests:",
        total_tests
    )

    print(
        "Validation tests passed:",
        passed_tests
    )

    print(
        "Validation tests failed:",
        failed_tests
    )

    print(
        "Model files checked:",
        len(model_files)
    )

    print(
        "Original input files unchanged:",
        input_unchanged
    )

    print(
        "Model files unchanged:",
        models_unchanged
    )

    print("Model retraining: False")
    print("Hyperparameter tuning: False")
    print("Test data used by STEP 39: False")

    print("Automatic diagnosis: False")

    print(
        "Automatic calorie prescription: False"
    )

    print(
        "Patient meal plan generated: False"
    )

    print("Nutrition verification: PENDING")
    print("Allergen verification: PENDING")
    print("Doctor approval: PENDING")
    print("Fresh independent holdout: PENDING")
    print("Clinical validation: PENDING")
    print("Clinical deployment: NOT APPROVED")

    print(
        "Patient meal plan status:",
        safety_gate["status"]
    )

    print("Engine status: SUCCESS")

    print(
        "\nResearch meal plan:",
        RESEARCH_OUTPUT
    )

    print(
        "Clinical meal plan:",
        CLINICAL_OUTPUT
    )

    print(
        "Patient response:",
        PATIENT_OUTPUT
    )

    print(
        "Ranking audit:",
        RANKING_AUDIT_FILE
    )

    print(
        "Reports saved:",
        REPORT_DIR
    )

    heading(
        "DAILY MEAL PLAN GENERATION COMPLETED"
    )


# ==============================================================
# 13. PROGRAM ENTRY POINT
# ==============================================================

if __name__ == "__main__":

    main()