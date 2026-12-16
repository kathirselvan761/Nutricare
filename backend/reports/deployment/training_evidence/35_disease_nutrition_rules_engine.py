
from pathlib import Path
from datetime import datetime
import hashlib
import json
import math
import re

import pandas as pd


# ==========================================================
# NUTRICARE AI
# STEP 35 - DISEASE NUTRITION RULES ENGINE
# ==========================================================

BASE = Path(__file__).resolve().parent.parent

CONFIG_DIR = BASE / "config"

NUTRITION_DIR = BASE / "data" / "nutrition"

REPORT_DIR = (
    BASE / "reports" / "nutrition" / "disease_rules"
)

REVIEW_FILE = (
    NUTRITION_DIR / "nutrition_allergen_review.csv"
)

RULES_FILE = (
    CONFIG_DIR / "disease_nutrition_rules.json"
)

CONFIG_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)


# ==========================================================
# 1. DISEASE RULE DEFINITIONS
# ==========================================================

def make_rule(
    name,
    aliases,
    nutrients,
    review_notes,
    specialist_required=False
):

    return {
        "display_name": name,
        "aliases": aliases,
        "required_nutrients": nutrients,
        "review_notes": review_notes,
        "specialist_review_required": specialist_required,
        "clinical_thresholds": {},
        "evidence_reference": "",
        "reviewed_by": "",
        "reviewed_at": "",
        "clinical_validation": "PENDING",
        "rule_status": "PROTOTYPE_ONLY"
    }


DISEASE_RULES = {

    "type2_diabetes": make_rule(
        "Type 2 Diabetes",
        [
            "diabetes",
            "type 2 diabetes",
            "type2 diabetes",
            "t2dm"
        ],
        [
            "carbs_g",
            "fiber_g",
            "added_sugar_g"
        ],
        [
            "Review carbohydrate quantity and portion size.",
            "Review dietary fiber and added sugar.",
            "Consider medication and hypoglycemia risk."
        ]
    ),

    "prediabetes": make_rule(
        "Prediabetes",
        ["pre diabetes", "pre-diabetes"],
        [
            "carbs_g",
            "fiber_g",
            "added_sugar_g"
        ],
        [
            "Review carbohydrate quality and quantity.",
            "Review dietary fiber."
        ]
    ),

    "hypertension": make_rule(
        "Hypertension",
        [
            "high blood pressure",
            "high bp"
        ],
        [
            "sodium_mg",
            "potassium_mg"
        ],
        [
            "Review sodium intake.",
            "Potassium suitability depends on kidney "
            "function and medications."
        ]
    ),

    "high_cholesterol": make_rule(
        "High Cholesterol",
        [
            "cholesterol",
            "dyslipidemia",
            "hyperlipidemia"
        ],
        [
            "saturated_fat_g",
            "fiber_g",
            "fat_g"
        ],
        [
            "Review saturated fat and dietary fiber.",
            "Consider overall dietary fat quality."
        ]
    ),

    "obesity": make_rule(
        "Obesity",
        ["obese"],
        [
            "calories_kcal",
            "protein_g",
            "fiber_g"
        ],
        [
            "Review individualized energy requirements.",
            "Review portion size and nutritional adequacy.",
            "Avoid automatic calorie restriction."
        ]
    ),

    "masld": make_rule(
        "Metabolic Dysfunction-Associated "
        "Steatotic Liver Disease",
        [
            "fatty liver",
            "nafld",
            "masld"
        ],
        [
            "calories_kcal",
            "added_sugar_g",
            "saturated_fat_g",
            "fiber_g"
        ],
        [
            "Review overall dietary pattern.",
            "Review added sugar and saturated fat.",
            "Consider liver disease severity."
        ],
        specialist_required=True
    ),

    "chronic_kidney_disease": make_rule(
        "Chronic Kidney Disease",
        [
            "ckd",
            "chronic kidney disease",
            "kidney disease"
        ],
        [
            "protein_g",
            "sodium_mg",
            "potassium_mg",
            "phosphorus_mg"
        ],
        [
            "Kidney disease stage must be reviewed.",
            "Review laboratory results and medications.",
            "Protein and mineral limits require "
            "individualized clinical guidance.",
            "Do not automatically restrict potassium."
        ],
        specialist_required=True
    ),

    "anemia": make_rule(
        "Anemia",
        [
            "anaemia",
            "iron deficiency anemia"
        ],
        [
            "iron_mg",
            "vitamin_c_mg"
        ],
        [
            "Determine the cause of anemia.",
            "Review iron and vitamin C where appropriate.",
            "Do not assume all anemia is iron deficiency."
        ],
        specialist_required=True
    ),

    "pcos": make_rule(
        "Polycystic Ovary Syndrome",
        [
            "pcod",
            "polycystic ovary syndrome"
        ],
        [
            "calories_kcal",
            "carbs_g",
            "fiber_g"
        ],
        [
            "Review overall dietary quality.",
            "Consider metabolic health and preferences.",
            "Avoid universal restrictive diet plans."
        ]
    ),

    "thyroid_disorder": make_rule(
        "Thyroid Disorder",
        [
            "thyroid",
            "hypothyroidism",
            "hyperthyroidism"
        ],
        [],
        [
            "Identify the thyroid disorder subtype.",
            "Review medication and food interactions.",
            "Do not apply automatic iodine restrictions."
        ],
        specialist_required=True
    ),

    "ibs": make_rule(
        "Irritable Bowel Syndrome",
        [
            "irritable bowel syndrome"
        ],
        [
            "fiber_g"
        ],
        [
            "Review individual food triggers.",
            "Review ingredients and portion sizes.",
            "Restrictive diets require professional review."
        ],
        specialist_required=True
    ),

    "celiac_disease": make_rule(
        "Celiac Disease",
        [
            "coeliac disease",
            "celiac"
        ],
        [],
        [
            "Verified gluten status is required.",
            "Review ingredient and cross-contact evidence."
        ],
        specialist_required=True
    ),

    "gluten_intolerance": make_rule(
        "Gluten Intolerance",
        [
            "gluten sensitivity",
            "gluten intolerance"
        ],
        [],
        [
            "Review the confirmed dietary restriction.",
            "Do not assume a diagnosis of celiac disease."
        ]
    ),

    "lactose_intolerance": make_rule(
        "Lactose Intolerance",
        [
            "lactose intolerance"
        ],
        [
            "lactose_g"
        ],
        [
            "Review lactose content.",
            "Consider individual tolerance.",
            "Dairy presence does not establish lactose amount."
        ]
    )
}


# ==========================================================
# 2. ALLERGEN FIELD MAPPING
# ==========================================================

ALLERGEN_FIELDS = {
    "gluten": "contains_gluten",
    "dairy": "contains_dairy",
    "milk": "contains_dairy",
    "egg": "contains_egg",
    "nuts": "contains_nuts",
    "tree_nuts": "contains_nuts",
    "soy": "contains_soy",
    "seafood": "contains_seafood",
    "fish": "contains_seafood",
    "shellfish": "contains_seafood",
    "peanuts": "contains_peanuts",
    "sesame": "contains_sesame",
    "mustard": "contains_mustard"
}


REQUIRED_VERIFICATION_FLAGS = [
    "recipe_match_verified",
    "nutrition_units_verified",
    "serving_size_verified",
    "source_license_verified",
    "source_authenticity_verified",
    "ingredient_list_verified",
    "allergen_verified",
    "nutrition_verified"
]


# ==========================================================
# 3. HELPER FUNCTIONS
# ==========================================================

def normalize(value):

    return re.sub(
        r"[^a-z0-9]+",
        "_",
        str(value).strip().lower()
    ).strip("_")


def clean_text(value):

    if pd.isna(value):
        return ""

    return str(value).strip()


def is_true(value):

    return clean_text(value).lower() in {
        "true",
        "yes",
        "1"
    }


def nutrient_value(value):

    try:

        number = float(value)

        if not math.isfinite(number):
            return None

        if number < 0:
            return None

        return number

    except (ValueError, TypeError):

        return None


def file_hash(path):

    sha = hashlib.sha256()

    with path.open("rb") as file:

        for block in iter(
            lambda: file.read(1024 * 1024),
            b""
        ):

            sha.update(block)

    return sha.hexdigest()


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


# ==========================================================
# 4. CONDITION NORMALIZATION
# ==========================================================

ALIAS_MAP = {}

for disease_id, rule in DISEASE_RULES.items():

    names = [
        disease_id,
        rule["display_name"]
    ] + rule["aliases"]

    for name in names:

        ALIAS_MAP[normalize(name)] = disease_id


def resolve_conditions(conditions):

    supported = []
    unsupported = []

    for condition in conditions:

        key = normalize(condition)

        disease_id = ALIAS_MAP.get(key)

        if disease_id:

            if disease_id not in supported:

                supported.append(disease_id)

        else:

            unsupported.append(str(condition))

    return supported, unsupported


# ==========================================================
# 5. RULE CONFIGURATION
# ==========================================================

def create_rules_configuration():

    return {

        "project": "NutriCare AI",

        "version": "1.0.0",

        "generated_at": (
            datetime.now().astimezone().isoformat()
        ),

        "engine_mode": "RESEARCH_PROTOTYPE",

        "clinical_use_allowed": False,

        "automatic_diagnosis": False,

        "automatic_medical_approval": False,

        "unknown_allergen_policy": "BLOCK",

        "unknown_condition_policy": "CLINICIAN_REVIEW",

        "missing_nutrition_policy": "BLOCK",

        "multiple_condition_policy": (
            "COMBINE_REQUIREMENTS_AND_REVIEW_CONFLICTS"
        ),

        "nutrition_threshold_policy": (
            "REQUIRE_INDIVIDUAL_CLINICIAN_DEFINED_LIMITS"
        ),

        "disease_rules": DISEASE_RULES,

        "allergen_fields": ALLERGEN_FIELDS
    }


# ==========================================================
# 6. ALLERGEN SCREENING
# ==========================================================

def screen_allergens(food, allergies):

    blockers = []

    if not is_true(food.get("allergen_verified")):

        blockers.append(
            "ALLERGEN_INFORMATION_NOT_VERIFIED"
        )

    for allergy in allergies:

        allergy_key = normalize(allergy)

        field = ALLERGEN_FIELDS.get(allergy_key)

        if field is None:

            blockers.append(
                f"UNSUPPORTED_ALLERGEN:{allergy_key}"
            )

            continue

        status = clean_text(
            food.get(field)
        ).upper()

        if status in {
            "TRUE",
            "YES",
            "1",
            "PRESENT",
            "CONTAINS"
        }:

            blockers.append(
                f"ALLERGEN_PRESENT:{allergy_key}"
            )

        elif status not in {
            "FALSE",
            "NO",
            "0",
            "ABSENT"
        }:

            blockers.append(
                f"ALLERGEN_UNKNOWN:{allergy_key}"
            )

        cross_contact = clean_text(
            food.get("cross_contact_status")
        ).upper()

        if cross_contact != "VERIFIED_ABSENT":

            blockers.append(
                f"CROSS_CONTACT_NOT_CLEARED:{allergy_key}"
            )

    return blockers


# ==========================================================
# 7. DISEASE NUTRITION SCREENING
# ==========================================================

def screen_food(food, patient):

    blockers = []
    review_notes = []
    required_nutrients = set()

    conditions = patient.get("conditions")
    allergies = patient.get("allergies")

    if not isinstance(conditions, list):

        blockers.append(
            "PATIENT_CONDITION_STATUS_UNKNOWN"
        )

        conditions = []

    if not isinstance(allergies, list):

        blockers.append(
            "PATIENT_ALLERGY_STATUS_UNKNOWN"
        )

        allergies = []

    supported, unsupported = resolve_conditions(
        conditions
    )

    # ------------------------------------------------------
    # Verify nutrition information
    # ------------------------------------------------------

    for flag in REQUIRED_VERIFICATION_FLAGS:

        if not is_true(food.get(flag)):

            blockers.append(
                f"UNVERIFIED:{flag}"
            )

    if not is_true(
        food.get("source_integrity_passed")
    ):

        blockers.append(
            "SOURCE_INTEGRITY_NOT_VERIFIED"
        )

    if not is_true(
        food.get("nutrition_schema_passed")
    ):

        blockers.append(
            "NUTRITION_SCHEMA_NOT_VERIFIED"
        )

    # ------------------------------------------------------
    # Nutrition basis and serving size
    # ------------------------------------------------------

    basis = clean_text(
        food.get("reviewed_nutrition_basis")
    )

    serving_size = nutrient_value(
        food.get("reviewed_serving_size_g")
    )

    if not basis:

        blockers.append(
            "NUTRITION_BASIS_UNKNOWN"
        )

    if serving_size is None or serving_size == 0:

        blockers.append(
            "SERVING_SIZE_UNKNOWN"
        )

    # ------------------------------------------------------
    # Apply condition-specific requirements
    # ------------------------------------------------------

    for disease_id in supported:

        rule = DISEASE_RULES[disease_id]

        required_nutrients.update(
            rule["required_nutrients"]
        )

        for note in rule["review_notes"]:

            review_notes.append(
                f"{disease_id}: {note}"
            )

        if rule["specialist_review_required"]:

            review_notes.append(
                f"SPECIALIST_REVIEW_REQUIRED:{disease_id}"
            )

        if rule["clinical_validation"] != "APPROVED":

            blockers.append(
                f"RULE_NOT_CLINICALLY_VALIDATED:{disease_id}"
            )

    for disease_id in unsupported:

        blockers.append(
            f"UNSUPPORTED_CONDITION:{disease_id}"
        )

    # ------------------------------------------------------
    # Multiple disease handling
    # ------------------------------------------------------

    if len(supported) > 1:

        review_notes.append(
            "MULTIPLE_CONDITIONS: "
            "Review combined nutrition requirements."
        )

    if (
        "hypertension" in supported
        and "chronic_kidney_disease" in supported
    ):

        review_notes.append(
            "POTENTIAL_CONFLICT: "
            "Potassium requirements need clinical review."
        )

    if (
        "obesity" in supported
        and "chronic_kidney_disease" in supported
    ):

        review_notes.append(
            "POTENTIAL_CONFLICT: "
            "Energy and protein targets require "
            "individualized assessment."
        )

    # ------------------------------------------------------
    # Check required nutrient availability
    # ------------------------------------------------------

    missing_nutrients = []

    for nutrient in sorted(required_nutrients):

        value = nutrient_value(
            food.get(nutrient)
        )

        if value is None:

            missing_nutrients.append(nutrient)

            blockers.append(
                f"MISSING_NUTRIENT:{nutrient}"
            )

    # ------------------------------------------------------
    # Condition-related dietary restrictions
    # ------------------------------------------------------

    if "celiac_disease" in supported:

        if "gluten" not in allergies:

            allergies = allergies + ["gluten"]

    # ------------------------------------------------------
    # Allergen screening
    # ------------------------------------------------------

    blockers.extend(
        screen_allergens(food, allergies)
    )

    # ------------------------------------------------------
    # Prototype safety gate
    # ------------------------------------------------------

    # This engine does not calculate medical nutrient limits.
    # It does not approve foods or prescribe meal plans.

    blockers.append(
        "CLINICAL_VALIDATION_PENDING"
    )

    blockers = list(dict.fromkeys(blockers))

    review_notes = list(dict.fromkeys(review_notes))

    return {

        "dish_id": clean_text(
            food.get("dish_id")
        ),

        "dish_name": clean_text(
            food.get("dish_name")
        ),

        "supported_conditions": supported,

        "unsupported_conditions": unsupported,

        "required_nutrients": sorted(
            required_nutrients
        ),

        "missing_nutrients": missing_nutrients,

        "blocking_reasons": blockers,

        "review_notes": review_notes,

        "screening_status": "BLOCKED_PENDING_REVIEW",

        "nutrition_suitability_confirmed": False,

        "doctor_approval_required": True,

        "clinical_use_allowed": False,

        "recommendation_allowed": False
    }


# ==========================================================
# 8. SAFETY TEST CASES
# ==========================================================

def run_safety_tests():

    tests = []

    sample_food = {
        "dish_id": "DEMO_001",
        "dish_name": "Synthetic test food",
        "contains_gluten": "UNKNOWN",
        "contains_peanuts": "TRUE",
        "allergen_verified": False
    }

    test_cases = [

        {
            "name": "Diabetes screening",
            "patient": {
                "conditions": ["type2_diabetes"],
                "allergies": []
            },
            "expected": "MISSING_NUTRIENT:carbs_g"
        },

        {
            "name": "Hypertension screening",
            "patient": {
                "conditions": ["hypertension"],
                "allergies": []
            },
            "expected": "MISSING_NUTRIENT:sodium_mg"
        },

        {
            "name": "Unknown gluten status",
            "patient": {
                "conditions": ["celiac disease"],
                "allergies": []
            },
            "expected": "ALLERGEN_UNKNOWN:gluten"
        },

        {
            "name": "Known peanut allergen",
            "patient": {
                "conditions": [],
                "allergies": ["peanuts"]
            },
            "expected": "ALLERGEN_PRESENT:peanuts"
        },

        {
            "name": "Unsupported disease",
            "patient": {
                "conditions": ["unknown_disease"],
                "allergies": []
            },
            "expected": (
                "UNSUPPORTED_CONDITION:unknown_disease"
            )
        },

        {
            "name": "Missing patient allergy history",
            "patient": {
                "conditions": ["hypertension"]
            },
            "expected": "PATIENT_ALLERGY_STATUS_UNKNOWN"
        },

        {
            "name": "Unknown allergen type",
            "patient": {
                "conditions": [],
                "allergies": ["unknown_allergen"]
            },
            "expected": (
                "UNSUPPORTED_ALLERGEN:unknown_allergen"
            )
        },

        {
            "name": "Multiple condition screening",
            "patient": {
                "conditions": [
                    "hypertension",
                    "ckd"
                ],
                "allergies": []
            },
            "expected": "MISSING_NUTRIENT:phosphorus_mg"
        },

        {
            "name": "Unverified nutrition source",
            "patient": {
                "conditions": [],
                "allergies": []
            },
            "expected": (
                "SOURCE_INTEGRITY_NOT_VERIFIED"
            )
        },

        {
            "name": "Clinical deployment safety gate",
            "patient": {
                "conditions": [],
                "allergies": []
            },
            "expected": "CLINICAL_VALIDATION_PENDING"
        }
    ]

    for case in test_cases:

        result = screen_food(
            sample_food,
            case["patient"]
        )

        passed = (

            case["expected"]
            in result["blocking_reasons"]

            and not result["clinical_use_allowed"]

            and not result["recommendation_allowed"]
        )

        tests.append({

            "test_name": case["name"],

            "expected_blocker": case["expected"],

            "status": (
                "PASS" if passed else "FAIL"
            )
        })

    return pd.DataFrame(tests)


# ==========================================================
# 9. MAIN FUNCTION
# ==========================================================

def main():

    print("=" * 70)

    print(
        "NUTRICARE AI - DISEASE NUTRITION RULES ENGINE"
    )

    print("=" * 70)

    if not REVIEW_FILE.is_file():

        raise FileNotFoundError(
            f"Missing nutrition review file: {REVIEW_FILE}"
        )

    review_hash = file_hash(REVIEW_FILE)

    model_hashes = {

        path: file_hash(path)

        for path in (
            BASE / "models"
        ).rglob("*.joblib")
    }

    # ------------------------------------------------------
    # Load nutrition review dataset
    # ------------------------------------------------------

    nutrition = pd.read_csv(
        REVIEW_FILE,
        low_memory=False
    )

    if nutrition.empty:

        raise ValueError(
            "Nutrition review dataset is empty"
        )

    required_columns = {
        "dish_id",
        "dish_name"
    }

    missing = (
        required_columns - set(nutrition.columns)
    )

    if missing:

        raise ValueError(
            f"Missing columns: {sorted(missing)}"
        )

    print("\nNUTRITION DATABASE")

    print(
        "Nutrition review records:",
        len(nutrition)
    )

    print(
        "Unique dish groups:",
        nutrition["dish_id"].nunique()
    )

    # ------------------------------------------------------
    # Save disease rule configuration
    # ------------------------------------------------------

    configuration = create_rules_configuration()

    rules_output = RULES_FILE

    if RULES_FILE.exists():

        timestamp = datetime.now().strftime(
            "%Y%m%d_%H%M%S_%f"
        )

        rules_output = CONFIG_DIR / (
            f"disease_nutrition_rules_{timestamp}.json"
        )

        print(
            "Existing rule configuration preserved."
        )

    save_json(
        configuration,
        rules_output
    )

    # ------------------------------------------------------
    # Create disease coverage report
    # ------------------------------------------------------

    coverage_records = []

    for disease_id, rule in DISEASE_RULES.items():

        required = rule["required_nutrients"]

        missing_columns = [

            column

            for column in required

            if column not in nutrition.columns
        ]

        coverage_records.append({

            "disease_id": disease_id,

            "disease_name": rule["display_name"],

            "required_nutrients": " | ".join(
                required
            ),

            "missing_dataset_columns": " | ".join(
                missing_columns
            ),

            "specialist_review_required": (
                rule["specialist_review_required"]
            ),

            "clinical_validation": "PENDING",

            "clinical_use_allowed": False
        })

    coverage = pd.DataFrame(
        coverage_records
    )

    coverage.to_csv(

        REPORT_DIR / "disease_rule_coverage.csv",

        index=False,

        encoding="utf-8-sig"
    )

    # ------------------------------------------------------
    # Execute safety tests
    # ------------------------------------------------------

    print("\nRUNNING SAFETY TESTS...")

    tests = run_safety_tests()

    print(
        tests.to_string(index=False)
    )

    tests.to_csv(

        REPORT_DIR / "disease_rule_safety_tests.csv",

        index=False,

        encoding="utf-8-sig"
    )

    passed_tests = int(
        tests["status"].eq("PASS").sum()
    )

    failed_tests = int(
        tests["status"].eq("FAIL").sum()
    )

    if failed_tests:

        raise ValueError(
            "Disease rules safety tests failed"
        )

    # ------------------------------------------------------
    # Prototype patient screening
    # ------------------------------------------------------

    demo_patient = {

        "patient_id": "DEMO_PATIENT_001",

        "conditions": [
            "type2_diabetes",
            "hypertension"
        ],

        "allergies": [
            "peanuts"
        ]
    }

    screening_records = []

    print("\nSCREENING NUTRITION REVIEW RECORDS...")

    for _, row in nutrition.iterrows():

        result = screen_food(
            row.to_dict(),
            demo_patient
        )

        screening_records.append({

            "dish_id": result["dish_id"],

            "dish_name": result["dish_name"],

            "conditions": " | ".join(
                result["supported_conditions"]
            ),

            "required_nutrients": " | ".join(
                result["required_nutrients"]
            ),

            "missing_nutrients": " | ".join(
                result["missing_nutrients"]
            ),

            "blocking_reasons": " | ".join(
                result["blocking_reasons"]
            ),

            "review_notes": " | ".join(
                result["review_notes"]
            ),

            "screening_status": (
                result["screening_status"]
            ),

            "clinical_use_allowed": False,

            "recommendation_allowed": False
        })

    screening = pd.DataFrame(
        screening_records
    )

    screening.to_csv(

        REPORT_DIR / "prototype_food_screening.csv",

        index=False,

        encoding="utf-8-sig"
    )

    # ------------------------------------------------------
    # Verify safety and file integrity
    # ------------------------------------------------------

    if screening["clinical_use_allowed"].any():

        raise ValueError(
            "Unexpected clinical approval"
        )

    if screening["recommendation_allowed"].any():

        raise ValueError(
            "Unexpected food recommendation approval"
        )

    review_unchanged = (
        file_hash(REVIEW_FILE) == review_hash
    )

    models_unchanged = all(

        path.is_file()

        and file_hash(path) == old_hash

        for path, old_hash in model_hashes.items()
    )

    if not review_unchanged:

        raise ValueError(
            "Nutrition review file modified"
        )

    if not models_unchanged:

        raise ValueError(
            "Model file integrity check failed"
        )

    # ------------------------------------------------------
    # Final summary
    # ------------------------------------------------------

    summary = {

        "project": "NutriCare AI",

        "step": 35,

        "engine_mode": "RESEARCH_PROTOTYPE",

        "condition_rule_groups": len(
            DISEASE_RULES
        ),

        "allergen_aliases": len(
            ALLERGEN_FIELDS
        ),

        "nutrition_records_loaded": len(
            nutrition
        ),

        "food_records_screened": len(
            screening
        ),

        "safety_tests": len(tests),

        "safety_tests_passed": passed_tests,

        "safety_tests_failed": failed_tests,

        "multiple_condition_handling": "ENABLED",

        "unknown_condition_handling": "ENABLED",

        "unknown_allergen_blocking": "ENABLED",

        "clinical_food_records_approved": 0,

        "food_recommendations_approved": 0,

        "clinically_validated_rules": 0,

        "clinical_thresholds_configured": 0,

        "automatic_diagnosis": False,

        "original_nutrition_review_unchanged": (
            review_unchanged
        ),

        "model_files_checked": len(
            model_hashes
        ),

        "model_files_unchanged": (
            models_unchanged
            if model_hashes
            else "NOT CHECKED"
        ),

        "model_retraining": False,

        "nutrition_verification": "PENDING",

        "allergen_verification": "PENDING",

        "doctor_approval": "PENDING",

        "fresh_independent_holdout": "PENDING",

        "clinical_validation": "PENDING",

        "clinical_deployment": "NOT APPROVED",

        "rules_configuration": str(
            rules_output
        ),

        "engine_status": "SUCCESS"
    }

    save_json(

        summary,

        REPORT_DIR / "disease_rules_summary.json"
    )

    pd.DataFrame([summary]).to_csv(

        REPORT_DIR / "disease_rules_summary.csv",

        index=False,

        encoding="utf-8-sig"
    )

    print("\n" + "=" * 70)

    print(
        "FINAL DISEASE NUTRITION RULES ENGINE SUMMARY"
    )

    print("=" * 70)

    for key, value in summary.items():

        label = (
            key.replace("_", " ").capitalize()
        )

        print(f"{label}: {value}")

    print("\nRules saved:", rules_output)

    print("Reports saved:", REPORT_DIR)

    print("\n" + "=" * 70)

    print(
        "DISEASE NUTRITION RULES ENGINE COMPLETED"
    )

    print("=" * 70)


# ==========================================================
# 10. EXECUTE MAIN FUNCTION
# ==========================================================

if __name__ == "__main__":
    main()
