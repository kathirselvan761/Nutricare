
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter
import hashlib
import json
import re

import pandas as pd


# ==========================================================
# NUTRICARE AI
# STEP 37 - FOOD SAFETY FILTERING ENGINE
# ==========================================================

BASE = Path(__file__).resolve().parent.parent

PROFILE_FILE = (
    BASE / "data" / "patient_profiles"
    / "demo_patient_profile.json"
)

NUTRITION_FILE = (
    BASE / "data" / "nutrition"
    / "nutrition_allergen_review.csv"
)

RULES_FILE = (
    BASE / "config"
    / "disease_nutrition_rules.json"
)

OUTPUT_DIR = (
    BASE / "data" / "recommendations"
)

REPORT_DIR = (
    BASE / "reports" / "food_safety"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)


# ==========================================================
# 1. CONFIGURATION
# ==========================================================

ENGINE_VERSION = "1.0.0"

# Clinical release is intentionally disabled.
CLINICAL_RELEASE_ENABLED = False

ALLERGEN_MAPPING = {
    "gluten": "contains_gluten",
    "wheat": "contains_gluten",
    "milk": "contains_dairy",
    "dairy": "contains_dairy",
    "egg": "contains_egg",
    "eggs": "contains_egg",
    "nuts": "contains_nuts",
    "soy": "contains_soy",
    "seafood": "contains_seafood",
    "fish": "contains_seafood",
    "shellfish": "contains_seafood"
}

# Peanut and tree-nut allergies are not interchangeable.
# A generic nuts field cannot establish peanut safety.

VERIFICATION_FIELDS = [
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

def normalize(value):

    if value is None:
        return ""

    return re.sub(
        r"[^a-z0-9]+",
        "_",
        str(value).strip().lower()
    ).strip("_")


def parse_boolean(value):

    if value is None:
        return None

    value = str(value).strip().lower()

    if value in {"true", "yes", "1", "1.0"}:
        return True

    if value in {"false", "no", "0", "0.0"}:
        return False

    return None


def read_json(path):

    if not path.is_file():
        raise FileNotFoundError(
            f"Required file missing: {path}"
        )

    with path.open(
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

    temporary = path.with_suffix(".tmp")

    temporary.write_text(
        json.dumps(
            data,
            indent=4,
            ensure_ascii=False,
            allow_nan=False
        ),
        encoding="utf-8"
    )

    temporary.replace(path)


def save_csv(dataframe, path):

    temporary = path.with_suffix(".tmp")

    dataframe.to_csv(
        temporary,
        index=False,
        encoding="utf-8-sig"
    )

    temporary.replace(path)


def file_hash(path):

    sha = hashlib.sha256()

    with path.open("rb") as file:

        for block in iter(
            lambda: file.read(1024 * 1024),
            b""
        ):

            sha.update(block)

    return sha.hexdigest()


# ==========================================================
# 3. PATIENT PROFILE VALIDATION
# ==========================================================

def validate_profile(profile):

    required_sections = [
        "patient_id",
        "health_information",
        "allergy_information",
        "dietary_information",
        "nutrition_requirements",
        "safety"
    ]

    for section in required_sections:

        if section not in profile:

            raise ValueError(
                f"Missing profile section: {section}"
            )

    patient_id = profile["patient_id"]

    if not isinstance(patient_id, str):
        raise ValueError("Invalid patient ID")

    if not re.fullmatch(
        r"[A-Za-z0-9_-]{1,64}",
        patient_id
    ):

        raise ValueError("Invalid patient ID")

    if profile.get("is_demo") is not True:

        raise ValueError(
            "This prototype supports demo profiles only"
        )

    health = profile["health_information"]
    allergy = profile["allergy_information"]
    dietary = profile["dietary_information"]

    for value, name in [
        (health, "health_information"),
        (allergy, "allergy_information"),
        (dietary, "dietary_information"),
        (profile["safety"], "safety"),
        (
            profile["nutrition_requirements"],
            "nutrition_requirements"
        )
    ]:

        if not isinstance(value, dict):

            raise ValueError(
                f"Invalid profile section: {name}"
            )

    for value, name in [
        (
            health.get("supported_conditions"),
            "supported_conditions"
        ),
        (
            health.get("unsupported_conditions"),
            "unsupported_conditions"
        ),
        (
            allergy.get("allergies"),
            "allergies"
        ),
        (
            profile["safety"].get("blocking_reasons"),
            "blocking_reasons"
        )
    ]:

        if not isinstance(value, list):

            raise ValueError(
                f"Invalid profile list: {name}"
            )

        if not all(
            isinstance(item, str)
            for item in value
        ):

            raise ValueError(
                f"Invalid list item: {name}"
            )

    return True


# ==========================================================
# 4. LOAD NUTRITION REVIEW DATA
# ==========================================================

def load_nutrition_data():

    if not NUTRITION_FILE.is_file():

        raise FileNotFoundError(
            f"Missing nutrition review dataset: "
            f"{NUTRITION_FILE}"
        )

    df = pd.read_csv(
        NUTRITION_FILE,
        dtype=str,
        keep_default_na=False,
        encoding="utf-8-sig",
        low_memory=False
    )

    df.columns = df.columns.str.strip()

    if df.columns.duplicated().any():

        raise ValueError(
            "Duplicate nutrition column names"
        )

    required = [
        "dish_id",
        "dish_name"
    ]

    missing = [
        column
        for column in required
        if column not in df.columns
    ]

    if missing:

        raise ValueError(
            f"Missing nutrition columns: {missing}"
        )

    if df.empty:

        raise ValueError(
            "Nutrition review dataset is empty"
        )

    df = df.copy()

    df["review_row_number"] = range(
        1,
        len(df) + 1
    )

    return df


# ==========================================================
# 5. PATIENT LEVEL SAFETY CHECK
# ==========================================================

def patient_safety_check(profile):

    blockers = []

    health = profile["health_information"]

    allergy = profile["allergy_information"]

    safety = profile["safety"]

    if health.get(
        "condition_history_confirmed"
    ) is not True:

        blockers.append(
            "CONDITION_HISTORY_NOT_CONFIRMED"
        )

    if allergy.get(
        "allergy_history_confirmed"
    ) is not True:

        blockers.append(
            "ALLERGY_HISTORY_NOT_CONFIRMED"
        )

    for condition in health.get(
        "unsupported_conditions", []
    ):

        blockers.append(
            f"UNSUPPORTED_CONDITION:{condition}"
        )

    for reason in safety.get(
        "blocking_reasons", []
    ):

        blockers.append(str(reason))

    if safety.get(
        "clinical_use_allowed"
    ) is not True:

        blockers.append(
            "PATIENT_CLINICAL_USE_NOT_APPROVED"
        )

    if safety.get(
        "recommendation_allowed"
    ) is not True:

        blockers.append(
            "PATIENT_RECOMMENDATION_NOT_APPROVED"
        )

    return list(dict.fromkeys(blockers))


# ==========================================================
# 6. NUTRITION VERIFICATION CHECK
# ==========================================================

def check_nutrition_verification(food):

    blockers = []

    for field in VERIFICATION_FIELDS:

        value = parse_boolean(
            food.get(field)
        )

        if value is not True:

            blockers.append(
                f"VERIFICATION_REQUIRED:{field}"
            )

    return blockers


# ==========================================================
# 7. ALLERGEN SCREENING
# ==========================================================

def check_allergens(food, profile):

    blockers = []

    allergy_info = profile[
        "allergy_information"
    ]

    if allergy_info.get(
        "allergy_history_confirmed"
    ) is not True:

        blockers.append(
            "PATIENT_ALLERGY_HISTORY_UNKNOWN"
        )

    if parse_boolean(
        food.get("allergen_verified")
    ) is not True:

        blockers.append(
            "FOOD_ALLERGEN_INFORMATION_UNVERIFIED"
        )

    allergies = allergy_info.get(
        "allergies", []
    )

    for allergy in allergies:

        allergy = normalize(allergy)

        if allergy in {
            "peanut",
            "peanuts",
            "groundnut",
            "groundnuts"
        }:

            field = "contains_peanuts"

        else:

            field = ALLERGEN_MAPPING.get(
                allergy
            )

        if field is None:

            blockers.append(
                f"UNSUPPORTED_ALLERGEN:{allergy}"
            )

            continue

        value = parse_boolean(
            food.get(field)
        )

        if value is True:

            blockers.append(
                f"ALLERGEN_PRESENT:{allergy}"
            )

        elif value is None:

            blockers.append(
                f"ALLERGEN_STATUS_UNKNOWN:{allergy}"
            )

        # Ingredient presence alone cannot establish
        # safety from cross-contact.

        blockers.append(
            f"CROSS_CONTACT_REVIEW_REQUIRED:{allergy}"
        )

    return blockers


# ==========================================================
# 8. DIETARY PREFERENCE SCREENING
# ==========================================================

def check_dietary_preferences(food, profile):

    blockers = []

    dietary = profile[
        "dietary_information"
    ]

    preference = normalize(
        dietary.get("dietary_preference")
    )

    food_diet = normalize(
        food.get("diet_type")
    )

    allowed_types = {

        "vegetarian": {
            "vegetarian",
            "vegan"
        },

        "vegan": {
            "vegan"
        },

        "eggetarian": {
            "vegetarian",
            "vegan",
            "eggetarian"
        }
    }

    if preference in allowed_types:

        if not food_diet:

            blockers.append(
                "FOOD_DIET_TYPE_UNKNOWN"
            )

        elif food_diet not in (
            allowed_types[preference]
        ):

            blockers.append(
                "DIETARY_PREFERENCE_MISMATCH"
            )

        if parse_boolean(
            food.get("recipe_match_verified")
        ) is not True:

            blockers.append(
                "DIETARY_INGREDIENT_REVIEW_REQUIRED"
            )

    elif preference not in {
        "non_vegetarian",
        "no_preference"
    }:

        blockers.append(
            "PATIENT_DIETARY_PREFERENCE_UNKNOWN"
        )

    dish_name = normalize(
        food.get("dish_name")
    )

    dislikes = dietary.get("food_dislikes")

    if isinstance(dislikes, list):

        for dislike in dislikes:

            if normalize(dislike) == dish_name:

                blockers.append(
                    "PATIENT_DISLIKED_FOOD"
                )

    restrictions = dietary.get(
        "dietary_restrictions"
    )

    if restrictions is None:

        blockers.append(
            "DIETARY_RESTRICTIONS_UNKNOWN"
        )

    elif not isinstance(restrictions, list):

        blockers.append(
            "INVALID_DIETARY_RESTRICTIONS"
        )

    else:

        for restriction in restrictions:

            blockers.append(
                "RESTRICTION_REVIEW_REQUIRED:"
                + normalize(restriction)
            )

    return blockers


# ==========================================================
# 9. DISEASE NUTRITION SCREENING
# ==========================================================

def check_disease_requirements(food, profile):

    blockers = []

    health = profile[
        "health_information"
    ]

    conditions = health.get(
        "supported_conditions", []
    )

    requirements = profile[
        "nutrition_requirements"
    ]

    required_nutrients = requirements.get(
        "required_nutrients", []
    )

    if not isinstance(required_nutrients, list):

        raise ValueError(
            "Invalid required nutrient list"
        )

    nutrient_mapping = {

        "calories": "calories_kcal",
        "energy": "calories_kcal",
        "protein": "protein_g",
        "carbohydrates": "carbs_g",
        "carbs": "carbs_g",
        "fat": "fat_g",
        "fiber": "fiber_g",
        "fibre": "fiber_g",
        "sugar": "sugar_g",
        "added_sugar": "added_sugar_g",
        "saturated_fat": "saturated_fat_g",
        "sodium": "sodium_mg",
        "potassium": "potassium_mg",
        "phosphorus": "phosphorus_mg",
        "calcium": "calcium_mg",
        "iron": "iron_mg",
        "glycemic_index": "gi_score"
    }

    for nutrient in required_nutrients:

        nutrient = normalize(nutrient)

        column = nutrient_mapping.get(
            nutrient,
            nutrient
        )

        value = food.get(column)

        try:

            numeric = float(value)

            valid = (
                pd.notna(numeric)
                and numeric >= 0
                and numeric != float("inf")
            )

        except (TypeError, ValueError):

            valid = False

        if not valid:

            blockers.append(
                f"REQUIRED_NUTRIENT_UNAVAILABLE:"
                f"{nutrient}"
            )

    for condition in conditions:

        # Clinical thresholds are not invented.
        # No disease-specific approval is performed.

        blockers.append(
            f"CLINICAL_RULE_REVIEW_REQUIRED:"
            f"{condition}"
        )

    if health.get("medications") is None:

        blockers.append(
            "MEDICATION_HISTORY_UNKNOWN"
        )

    elif health.get("medications"):

        blockers.append(
            "FOOD_MEDICATION_INTERACTION_REVIEW_REQUIRED"
        )

    if conditions and requirements.get(
        "clinician_defined_limits"
    ) is None:

        blockers.append(
            "CLINICIAN_NUTRIENT_LIMITS_NOT_CONFIGURED"
        )

    return blockers


# ==========================================================
# 10. INDIVIDUAL FOOD SCREENING
# ==========================================================

def evaluate_food(food, profile):

    reasons = []

    if not str(
        food.get("dish_id", "")
    ).strip():

        reasons.append(
            "MISSING_DISH_ID"
        )

    if not str(
        food.get("dish_name", "")
    ).strip():

        reasons.append(
            "MISSING_DISH_NAME"
        )

    reasons.extend(
        patient_safety_check(profile)
    )

    reasons.extend(
        check_nutrition_verification(food)
    )

    reasons.extend(
        check_allergens(food, profile)
    )

    reasons.extend(
        check_dietary_preferences(
            food,
            profile
        )
    )

    reasons.extend(
        check_disease_requirements(
            food,
            profile
        )
    )

    if not CLINICAL_RELEASE_ENABLED:

        reasons.append(
            "CLINICAL_RELEASE_DISABLED"
        )

    # Mandatory fail-closed gate.
    # A future validated rules engine is required.

    reasons.append(
        "CLINICAL_RULE_EXECUTION_NOT_IMPLEMENTED"
    )

    reasons = list(
        dict.fromkeys(reasons)
    )

    return {

        "patient_id": profile["patient_id"],

        "food_safety_status": (
            "BLOCKED"
            if reasons
            else "ELIGIBLE"
        ),

        "food_safety_eligible": (
            len(reasons) == 0
        ),

        "blocking_reason_count": len(reasons),

        "blocking_reasons": " | ".join(
            reasons
        ),

        "blocking_reasons_json": json.dumps(
            reasons
        ),

        "clinical_recommendation_allowed": False
    }


# ==========================================================
# 11. SAFETY ENGINE TESTS
# ==========================================================

def run_tests(profile):

    tests = []

    def record(name, passed):

        tests.append({

            "test": name,

            "status": (
                "PASS"
                if passed
                else "FAIL"
            )
        })

    sample_food = {

        "dish_id": "TEST_DISH_001",

        "dish_name": "Test food",

        "diet_type": "vegetarian",

        "contains_peanuts": "False",

        "contains_gluten": "False",

        "contains_dairy": "False",

        "contains_egg": "False",

        "contains_nuts": "False",

        "contains_soy": "False",

        "contains_seafood": "False"
    }

    for field in VERIFICATION_FIELDS:

        sample_food[field] = "True"

    record(
        "True boolean parsing",
        parse_boolean("True") is True
    )

    record(
        "False boolean parsing",
        parse_boolean("False") is False
    )

    record(
        "Unknown boolean preserved",
        parse_boolean("") is None
    )

    unverified = {
        **sample_food,
        "nutrition_verified": "False"
    }

    record(
        "Unverified nutrition blocked",
        "VERIFICATION_REQUIRED:nutrition_verified"
        in check_nutrition_verification(
            unverified
        )
    )

    missing = sample_food.copy()

    missing.pop("source_license_verified")

    record(
        "Missing source verification blocked",
        "VERIFICATION_REQUIRED:source_license_verified"
        in check_nutrition_verification(
            missing
        )
    )

    allergy_profile = {

        **profile,

        "allergy_information": {

            "allergies": ["peanuts"],

            "allergy_history_confirmed": True
        }
    }

    peanut_food = {

        **sample_food,

        "contains_peanuts": "True"
    }

    record(
        "Known peanut allergen blocked",
        "ALLERGEN_PRESENT:peanuts"
        in check_allergens(
            peanut_food,
            allergy_profile
        )
    )

    unknown_food = sample_food.copy()

    unknown_food.pop("contains_peanuts")

    record(
        "Unknown peanut status blocked",
        "ALLERGEN_STATUS_UNKNOWN:peanuts"
        in check_allergens(
            unknown_food,
            allergy_profile
        )
    )

    record(
        "Cross-contact review enforced",
        "CROSS_CONTACT_REVIEW_REQUIRED:peanuts"
        in check_allergens(
            sample_food,
            allergy_profile
        )
    )

    vegetarian_profile = {

        **profile,

        "dietary_information": {

            **profile["dietary_information"],

            "dietary_preference": "vegetarian"
        }
    }

    nonveg_food = {

        **sample_food,

        "diet_type": "non_vegetarian"
    }

    record(
        "Dietary preference mismatch blocked",
        "DIETARY_PREFERENCE_MISMATCH"
        in check_dietary_preferences(
            nonveg_food,
            vegetarian_profile
        )
    )

    disease_profile = {

        **profile,

        "health_information": {

            **profile["health_information"],

            "supported_conditions": [
                "type2_diabetes",
                "hypertension"
            ]
        }
    }

    disease_reasons = (
        check_disease_requirements(
            sample_food,
            disease_profile
        )
    )

    record(
        "Multiple condition review enforced",
        all(
            f"CLINICAL_RULE_REVIEW_REQUIRED:{c}"
            in disease_reasons
            for c in [
                "type2_diabetes",
                "hypertension"
            ]
        )
    )

    result = evaluate_food(
        sample_food,
        profile
    )

    record(
        "Clinical release gate enforced",
        result["food_safety_eligible"] is False
    )

    record(
        "Automatic clinical approval prevented",
        result[
            "clinical_recommendation_allowed"
        ] is False
    )

    return tests


# ==========================================================
# 12. MAIN FUNCTION
# ==========================================================

def main():

    print("=" * 70)

    print(
        "NUTRICARE AI - FOOD SAFETY FILTERING"
    )

    print("=" * 70)

    # ------------------------------------------------------
    # Load required files
    # ------------------------------------------------------

    profile = read_json(PROFILE_FILE)

    validate_profile(profile)

    rules = read_json(RULES_FILE)

    if not rules:

        raise ValueError(
            "Disease rules configuration is empty"
        )

    nutrition = load_nutrition_data()

    print("\nINPUT VERIFICATION")

    print("Patient profile loading: SUCCESS")

    print("Disease rules JSON loading: SUCCESS")

    print("Nutrition dataset loading: SUCCESS")

    print(
        "Patient ID:",
        profile["patient_id"]
    )

    print(
        "Nutrition candidate rows:",
        len(nutrition)
    )

    print(
        "Unique dish groups:",
        nutrition["dish_id"].nunique()
    )

    missing_verification_fields = [

        field

        for field in VERIFICATION_FIELDS

        if field not in nutrition.columns
    ]

    print(
        "Missing verification fields:",
        missing_verification_fields
    )

    # Missing fields are never treated as approval.

    # ------------------------------------------------------
    # Input and model integrity snapshots
    # ------------------------------------------------------

    protected_files = [

        PROFILE_FILE,

        NUTRITION_FILE,

        RULES_FILE
    ]

    input_hashes = {

        path: file_hash(path)

        for path in protected_files
    }

    model_hashes = {

        path: file_hash(path)

        for path in (
            BASE / "models"
        ).rglob("*.joblib")
    }

    # ------------------------------------------------------
    # Run safety tests
    # ------------------------------------------------------

    tests = run_tests(profile)

    passed = sum(

        test["status"] == "PASS"

        for test in tests
    )

    failed = len(tests) - passed

    print("\nSAFETY ENGINE TESTS")

    for test in tests:

        print(
            test["test"],
            ":",
            test["status"]
        )

    save_json(

        tests,

        REPORT_DIR /
        "food_safety_validation_tests.json"
    )

    if failed:

        raise ValueError(
            "Food safety validation tests failed"
        )

    # ------------------------------------------------------
    # Evaluate every food candidate
    # ------------------------------------------------------

    print("\nFILTERING FOOD CANDIDATES...")

    results = []

    reason_counter = Counter()

    for food in nutrition.to_dict(
        orient="records"
    ):

        evaluation = evaluate_food(
            food,
            profile
        )

        reasons = json.loads(
            evaluation["blocking_reasons_json"]
        )

        reason_counter.update(reasons)

        results.append({

            **food,

            **evaluation
        })

    evaluated = pd.DataFrame(results)

    eligible = evaluated.loc[
        evaluated["food_safety_eligible"]
        == True
    ].copy()

    blocked = evaluated.loc[
        evaluated["food_safety_eligible"]
        == False
    ].copy()

    if len(eligible) + len(blocked) != len(
        nutrition
    ):

        raise ValueError(
            "Food candidate count mismatch"
        )

    if not eligible.empty:

        raise ValueError(
            "Unexpected eligible food detected "
            "while clinical release is disabled"
        )

    # ------------------------------------------------------
    # Output files
    # ------------------------------------------------------

    evaluated_file = (

        OUTPUT_DIR /
        "food_safety_evaluated.csv"
    )

    eligible_file = (

        OUTPUT_DIR /
        "eligible_foods.csv"
    )

    blocked_file = (

        OUTPUT_DIR /
        "blocked_foods.csv"
    )

    reason_file = (

        REPORT_DIR /
        "food_blocking_reason_summary.csv"
    )

    reason_df = pd.DataFrame(

        reason_counter.most_common(),

        columns=[
            "blocking_reason",
            "affected_candidate_rows"
        ]
    )

    # ------------------------------------------------------
    # Verify input and model integrity
    # ------------------------------------------------------

    inputs_unchanged = all(

        path.is_file()

        and file_hash(path) == old_hash

        for path, old_hash
        in input_hashes.items()
    )

    models_unchanged = all(

        path.is_file()

        and file_hash(path) == old_hash

        for path, old_hash
        in model_hashes.items()
    )

    if not inputs_unchanged:

        raise ValueError(
            "Original input file integrity failed"
        )

    if not models_unchanged:

        raise ValueError(
            "Model file integrity failed"
        )

    save_csv(
        evaluated,
        evaluated_file
    )

    save_csv(
        eligible,
        eligible_file
    )

    save_csv(
        blocked,
        blocked_file
    )

    save_csv(
        reason_df,
        reason_file
    )

    # ------------------------------------------------------
    # Final report
    # ------------------------------------------------------

    summary = {

        "project": "NutriCare AI",

        "step": 37,

        "engine_version": ENGINE_VERSION,

        "created_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "patient_id": profile["patient_id"],

        "demo_patient": True,

        "patient_profile_verified": True,

        "nutrition_dataset_loaded": True,

        "disease_rules_configuration_loaded": True,

        "disease_rules_clinically_executed": False,

        "total_food_candidate_rows": len(
            evaluated
        ),

        "unique_dish_groups": int(
            evaluated["dish_id"].nunique()
        ),

        "eligible_food_candidate_rows": len(
            eligible
        ),

        "blocked_food_candidate_rows": len(
            blocked
        ),

        "unique_eligible_dishes": int(
            eligible["dish_id"].nunique()
        ),

        "unique_blocked_dishes": int(
            blocked["dish_id"].nunique()
        ),

        "missing_verification_fields":
            missing_verification_fields,

        "nutrition_verification_gate": "ENABLED",

        "allergen_screening": "ENABLED",

        "unknown_allergen_blocking": "ENABLED",

        "dietary_preference_screening": "ENABLED",

        "multiple_condition_review_gate": "ENABLED",

        "clinical_thresholds_applied": False,

        "automatic_food_approval": False,

        "validation_tests": len(tests),

        "validation_tests_passed": passed,

        "validation_tests_failed": failed,

        "original_input_files_unchanged":
            inputs_unchanged,

        "model_files_checked": len(model_hashes),

        "model_files_unchanged": (

            models_unchanged

            if model_hashes

            else "NOT CHECKED"
        ),

        "model_retraining": False,

        "ml_food_ranking_performed": False,

        "nutrition_verification": "PENDING",

        "allergen_verification": "PENDING",

        "doctor_approval": "PENDING",

        "fresh_independent_holdout": "PENDING",

        "clinical_validation": "PENDING",

        "clinical_deployment": "NOT APPROVED",

        "recommendation_status":
            "BLOCKED_PENDING_VERIFICATION",

        "filtering_engine_status": "SUCCESS"
    }

    save_json(

        summary,

        REPORT_DIR /
        "food_safety_summary.json"
    )

    print("\nTOP FOOD BLOCKING REASONS")

    print(
        reason_df.head(15).to_string(
            index=False
        )
    )

    print("\n" + "=" * 70)

    print(
        "FINAL FOOD SAFETY FILTERING SUMMARY"
    )

    print("=" * 70)

    for key, value in summary.items():

        label = key.replace(
            "_", " "
        ).capitalize()

        print(f"{label}: {value}")

    print(
        "\nEvaluated foods:",
        evaluated_file
    )

    print(
        "Eligible foods:",
        eligible_file
    )

    print(
        "Blocked foods:",
        blocked_file
    )

    print(
        "Reports saved:",
        REPORT_DIR
    )

    print(
        "\nACTION REQUIRED: Qualified nutrition, "
        "recipe, allergen and clinical rule review."
    )

    print("\n" + "=" * 70)

    print(
        "FOOD SAFETY FILTERING COMPLETED"
    )

    print("=" * 70)


# ==========================================================
# 13. EXECUTE MAIN FUNCTION
# ==========================================================

if __name__ == "__main__":
    main()
