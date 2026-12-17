
from pathlib import Path
from datetime import datetime, timezone
import importlib.util
import hashlib
import json
import math
import re


# ==========================================================
# NUTRICARE AI
# STEP 36 - PATIENT NUTRITION PROFILE ENGINE
# ==========================================================

BASE = Path(__file__).resolve().parent.parent

PROFILE_DIR = BASE / "data" / "patient_profiles"
REPORT_DIR = BASE / "reports" / "patient_profiles"

RULES_FILE = (
    BASE / "src" /
    "35_disease_nutrition_rules_engine.py"
)

PROFILE_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)


# ==========================================================
# 1. CONFIGURATION
# ==========================================================

DIETARY_PREFERENCES = {
    "vegetarian",
    "non_vegetarian",
    "vegan",
    "eggetarian",
    "no_preference",
    "unknown"
}

ACTIVITY_LEVELS = {
    "sedentary",
    "light",
    "moderate",
    "active",
    "very_active",
    "unknown"
}

HEALTH_GOALS = {
    "weight_loss",
    "weight_gain",
    "weight_maintenance",
    "disease_management",
    "general_health",
    "unknown"
}


# ==========================================================
# 2. HELPER FUNCTIONS
# ==========================================================

def normalize(value):
    return re.sub(
        r"[^a-z0-9]+",
        "_",
        str(value).strip().lower()
    ).strip("_")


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


def file_hash(path):

    sha = hashlib.sha256()

    with path.open("rb") as file:

        for block in iter(
            lambda: file.read(1024 * 1024),
            b""
        ):
            sha.update(block)

    return sha.hexdigest()


def validate_number(
    value,
    field,
    minimum,
    maximum,
    required=False
):

    if value is None or value == "":

        if required:
            raise ValueError(
                f"Missing required field: {field}"
            )

        return None

    if isinstance(value, bool):
        raise ValueError(
            f"Invalid numeric value: {field}"
        )

    try:
        number = float(value)

    except (TypeError, ValueError):
        raise ValueError(
            f"Invalid numeric value: {field}"
        )

    if not math.isfinite(number):
        raise ValueError(
            f"Non-finite value: {field}"
        )

    if not minimum <= number <= maximum:
        raise ValueError(
            f"{field} outside supported input range"
        )

    return number


def validate_list(value, field, required=False):

    if value is None:

        if required:
            raise ValueError(
                f"Missing required field: {field}"
            )

        return None

    if not isinstance(value, list):
        raise ValueError(
            f"{field} must be a list"
        )

    cleaned = []

    for item in value:

        if not isinstance(item, str):
            raise ValueError(
                f"Invalid list item: {field}"
            )

        item = item.strip()

        if not item:
            raise ValueError(
                f"Empty list item: {field}"
            )

        if item not in cleaned:
            cleaned.append(item)

    return cleaned


def validate_category(value, allowed, field):

    if value is None or value == "":
        return "unknown"

    result = normalize(value)

    if result not in allowed:
        raise ValueError(
            f"Unsupported {field}: {value}"
        )

    return result


# ==========================================================
# 3. LOAD DISEASE RULES ENGINE
# ==========================================================

def load_rules_engine():

    if not RULES_FILE.is_file():
        raise FileNotFoundError(
            f"Missing rules engine: {RULES_FILE}"
        )

    spec = importlib.util.spec_from_file_location(
        "disease_rules_engine",
        RULES_FILE
    )

    module = importlib.util.module_from_spec(spec)

    spec.loader.exec_module(module)

    return module


# ==========================================================
# 4. BMI AND AGE FEATURES
# ==========================================================

def calculate_bmi(weight_kg, height_cm):

    height_m = height_cm / 100

    return round(
        weight_kg / (height_m ** 2),
        2
    )


def get_age_group(age):

    if 18 <= age <= 25:
        return "18-25"

    if 26 <= age <= 35:
        return "26-35"

    if 36 <= age <= 45:
        return "36-45"

    if 46 <= age <= 55:
        return "46-55"

    if 56 <= age <= 65:
        return "56-65"

    if age > 65:
        return "above_65"

    return "unsupported_age"


# ==========================================================
# 5. PATIENT PROFILE ENGINE
# ==========================================================

def create_patient_profile(patient, rules):

    if not isinstance(patient, dict):
        raise ValueError(
            "Patient input must be a dictionary"
        )

    warnings = []
    blockers = []

    # ------------------------------------------------------
    # Patient identity
    # ------------------------------------------------------

    patient_id = patient.get("patient_id")

    if not isinstance(patient_id, str):
        raise ValueError("Patient ID is required")

    patient_id = patient_id.strip()

    if not re.fullmatch(
        r"[A-Za-z0-9_-]{1,64}",
        patient_id
    ):
        raise ValueError("Invalid patient ID")

    # ------------------------------------------------------
    # Basic measurements
    # ------------------------------------------------------

    age = validate_number(
        patient.get("age"),
        "age",
        18,
        120,
        required=True
    )

    if not age.is_integer():
        raise ValueError(
            "Age must be a whole number"
        )

    age = int(age)

    height = validate_number(
        patient.get("height_cm"),
        "height_cm",
        50,
        250,
        required=True
    )

    weight = validate_number(
        patient.get("weight_kg"),
        "weight_kg",
        15,
        500,
        required=True
    )

    waist = validate_number(
        patient.get("waist_cm"),
        "waist_cm",
        20,
        300
    )

    bmi = calculate_bmi(weight, height)

    age_group = get_age_group(age)

    # ------------------------------------------------------
    # Diagnosed conditions
    # ------------------------------------------------------

    conditions = validate_list(
        patient.get("conditions"),
        "conditions",
        required=True
    )

    supported, unsupported = (
        rules.resolve_conditions(conditions)
    )

    for condition in unsupported:

        blockers.append(
            f"UNSUPPORTED_CONDITION:{condition}"
        )

    # An empty list is not automatically proof
    # that a patient has no diagnosed conditions.

    condition_history_confirmed = (
        patient.get(
            "condition_history_confirmed"
        ) is True
    )

    if not condition_history_confirmed:

        blockers.append(
            "CONDITION_HISTORY_NOT_CONFIRMED"
        )

    # ------------------------------------------------------
    # Allergy information
    # ------------------------------------------------------

    allergies = validate_list(
        patient.get("allergies"),
        "allergies",
        required=True
    )

    normalized_allergies = list(
        dict.fromkeys(
            normalize(item)
            for item in allergies
        )
    )

    allergy_history_confirmed = (
        patient.get(
            "allergy_history_confirmed"
        ) is True
    )

    if not allergy_history_confirmed:

        blockers.append(
            "ALLERGY_HISTORY_NOT_CONFIRMED"
        )

    for allergy in normalized_allergies:

        if allergy not in rules.ALLERGEN_FIELDS:

            blockers.append(
                f"UNSUPPORTED_ALLERGEN:{allergy}"
            )

    # ------------------------------------------------------
    # Dietary and lifestyle information
    # ------------------------------------------------------

    dietary_preference = validate_category(
        patient.get("dietary_preference"),
        DIETARY_PREFERENCES,
        "dietary_preference"
    )

    activity = validate_category(
        patient.get("activity_level"),
        ACTIVITY_LEVELS,
        "activity_level"
    )

    health_goal = validate_category(
        patient.get("health_goal"),
        HEALTH_GOALS,
        "health_goal"
    )

    sleep_hours = validate_number(
        patient.get("sleep_hours"),
        "sleep_hours",
        0,
        24
    )

    food_preferences = validate_list(
        patient.get("food_preferences"),
        "food_preferences"
    )

    food_dislikes = validate_list(
        patient.get("food_dislikes"),
        "food_dislikes"
    )

    dietary_restrictions = validate_list(
        patient.get("dietary_restrictions"),
        "dietary_restrictions"
    )

    medications = validate_list(
        patient.get("medications"),
        "medications"
    )

    if medications is None:

        warnings.append(
            "MEDICATION_HISTORY_UNKNOWN"
        )

    if dietary_restrictions is None:

        warnings.append(
            "DIETARY_RESTRICTIONS_UNKNOWN"
        )

    # ------------------------------------------------------
    # Optional clinical measurements
    # ------------------------------------------------------

    systolic_bp = validate_number(
        patient.get("systolic_bp_mmhg"),
        "systolic_bp_mmhg",
        1,
        400
    )

    diastolic_bp = validate_number(
        patient.get("diastolic_bp_mmhg"),
        "diastolic_bp_mmhg",
        1,
        300
    )

    glucose = validate_number(
        patient.get("blood_glucose_mg_dl"),
        "blood_glucose_mg_dl",
        1,
        2000
    )

    hba1c = validate_number(
        patient.get("hba1c_percent"),
        "hba1c_percent",
        0.1,
        30
    )

    if (
        systolic_bp is not None
        and diastolic_bp is not None
        and systolic_bp <= diastolic_bp
    ):

        blockers.append(
            "BLOOD_PRESSURE_VALUES_REQUIRE_REVIEW"
        )

    glucose_context = patient.get(
        "glucose_measurement_context"
    )

    if glucose is not None and not glucose_context:

        warnings.append(
            "GLUCOSE_MEASUREMENT_CONTEXT_UNKNOWN"
        )

    # ------------------------------------------------------
    # Condition-specific requirements
    # ------------------------------------------------------

    required_nutrients = set()

    specialist_review = []

    for condition in supported:

        rule = rules.DISEASE_RULES[condition]

        required_nutrients.update(
            rule["required_nutrients"]
        )

        if rule["specialist_review_required"]:

            specialist_review.append(condition)

    # ------------------------------------------------------
    # Generate condition features
    # ------------------------------------------------------

    condition_features = {}

    for condition in rules.DISEASE_RULES:

        if condition in supported:

            condition_features[
                f"has_{condition}"
            ] = 1

        elif (
            condition_history_confirmed
            and not unsupported
        ):

            condition_features[
                f"has_{condition}"
            ] = 0

        else:

            condition_features[
                f"has_{condition}"
            ] = None

    # ------------------------------------------------------
    # Clinical safety gate
    # ------------------------------------------------------

    blockers.extend([
        "CLINICAL_VALIDATION_PENDING",
        "NUTRITION_VERIFICATION_PENDING",
        "DOCTOR_REVIEW_REQUIRED"
    ])

    profile = {

        "profile_version": "1.0.0",

        "patient_id": patient_id,

        "created_at": (
            datetime.now(timezone.utc).isoformat()
        ),

        "is_demo": (
            patient.get("is_demo") is True
        ),

        "demographics": {
            "age": age,
            "age_group": age_group,
            "gender": patient.get("gender")
        },

        "body_measurements": {
            "height_cm": height,
            "weight_kg": weight,
            "waist_cm": waist,
            "bmi": bmi
        },

        "health_information": {
            "reported_conditions": conditions,
            "supported_conditions": supported,
            "unsupported_conditions": unsupported,
            "condition_history_confirmed":
                condition_history_confirmed,
            "medications": medications
        },

        "allergy_information": {
            "allergies": normalized_allergies,
            "allergy_history_confirmed":
                allergy_history_confirmed
        },

        "dietary_information": {
            "dietary_preference":
                dietary_preference,
            "food_preferences":
                food_preferences,
            "food_dislikes":
                food_dislikes,
            "dietary_restrictions":
                dietary_restrictions
        },

        "lifestyle_information": {
            "activity_level": activity,
            "sleep_hours": sleep_hours,
            "health_goal": health_goal
        },

        "clinical_measurements": {
            "systolic_bp_mmhg": systolic_bp,
            "diastolic_bp_mmhg": diastolic_bp,
            "blood_glucose_mg_dl": glucose,
            "glucose_measurement_context":
                glucose_context,
            "hba1c_percent": hba1c
        },

        "engineered_features": {
            "age": age,
            "age_group": age_group,
            "bmi": bmi,
            "recorded_condition_count":
                len(conditions),
            **condition_features
        },

        "nutrition_requirements": {
            "required_nutrients":
                sorted(required_nutrients),
            "specialist_review_conditions":
                specialist_review,
            "daily_calorie_target": None,
            "daily_protein_target_g": None,
            "daily_carb_target_g": None,
            "daily_fat_target_g": None,
            "clinician_defined_limits": None
        },

        "rules_engine_input": {
            "patient_id": patient_id,
            "conditions": conditions,
            "allergies": normalized_allergies,
            "condition_history_confirmed":
                condition_history_confirmed,
            "allergy_history_confirmed":
                allergy_history_confirmed
        },

        "safety": {
            "warnings": warnings,
            "blocking_reasons":
                list(dict.fromkeys(blockers)),
            "automatic_diagnosis": False,
            "ml_input_ready": False,
            "doctor_approval_required": True,
            "nutrition_suitability_confirmed": False,
            "clinical_use_allowed": False,
            "recommendation_allowed": False,
            "clinical_deployment": "NOT APPROVED"
        },

        "profile_status":
            "CREATED_PENDING_REVIEW"
    }

    return profile


# ==========================================================
# 6. DEMONSTRATION PATIENT
# ==========================================================

DEMO_PATIENT = {

    "patient_id": "DEMO_PATIENT_001",

    "is_demo": True,

    "age": 45,

    "gender": "male",

    "height_cm": 170,

    "weight_kg": 78,

    "waist_cm": None,

    "conditions": [
        "type2_diabetes",
        "hypertension"
    ],

    "condition_history_confirmed": True,

    "allergies": [
        "peanuts"
    ],

    "allergy_history_confirmed": True,

    "dietary_preference": "vegetarian",

    "activity_level": "light",

    "sleep_hours": 7,

    "health_goal": "disease_management",

    "food_preferences": [
        "idli",
        "dosa",
        "sambar"
    ],

    "food_dislikes": [],

    "dietary_restrictions": [],

    "medications": None,

    "systolic_bp_mmhg": None,

    "diastolic_bp_mmhg": None,

    "blood_glucose_mg_dl": None,

    "hba1c_percent": None
}


# ==========================================================
# 7. PROFILE VALIDATION TESTS
# ==========================================================

def run_tests(rules):

    results = []

    def record(name, passed):

        results.append({
            "test": name,
            "status": "PASS" if passed else "FAIL"
        })

    def expect_error(name, updates):

        patient = {
            **DEMO_PATIENT,
            **updates
        }

        try:
            create_patient_profile(patient, rules)

        except ValueError:
            record(name, True)

        else:
            record(name, False)

    profile = create_patient_profile(
        DEMO_PATIENT,
        rules
    )

    record(
        "Valid patient profile",
        profile["profile_status"]
        == "CREATED_PENDING_REVIEW"
    )

    record(
        "BMI calculation",
        abs(
            profile["body_measurements"]["bmi"]
            - 26.99
        ) < 0.01
    )

    record(
        "Age group calculation",
        profile["demographics"]["age_group"]
        == "36-45"
    )

    expect_error(
        "Invalid height",
        {"height_cm": 0}
    )

    expect_error(
        "Invalid weight",
        {"weight_kg": -10}
    )

    expect_error(
        "Unsupported child profile",
        {"age": 12}
    )

    expect_error(
        "Missing allergy information",
        {"allergies": None}
    )

    expect_error(
        "Missing condition information",
        {"conditions": None}
    )

    expect_error(
        "Invalid patient ID",
        {"patient_id": "../patient"}
    )

    expect_error(
        "Non-finite measurement",
        {"weight_kg": float("nan")}
    )

    unknown = create_patient_profile(
        {
            **DEMO_PATIENT,
            "conditions": ["unknown_condition"]
        },
        rules
    )

    record(
        "Unknown condition blocking",
        "UNSUPPORTED_CONDITION:unknown_condition"
        in unknown["safety"]["blocking_reasons"]
    )

    unconfirmed = create_patient_profile(
        {
            **DEMO_PATIENT,
            "allergies": [],
            "allergy_history_confirmed": False
        },
        rules
    )

    record(
        "Unconfirmed allergy history blocking",
        "ALLERGY_HISTORY_NOT_CONFIRMED"
        in unconfirmed["safety"]["blocking_reasons"]
    )

    record(
        "Multiple condition handling",
        len(
            profile["health_information"]
            ["supported_conditions"]
        ) == 2
    )

    record(
        "Clinical recommendation safety gate",
        not profile["safety"]["clinical_use_allowed"]
        and not profile["safety"]
        ["recommendation_allowed"]
    )

    return results


# ==========================================================
# 8. MAIN FUNCTION
# ==========================================================

def main():

    print("=" * 70)
    print("NUTRICARE AI - PATIENT NUTRITION PROFILE")
    print("=" * 70)

    rules = load_rules_engine()

    print("\nDisease rules engine loading: SUCCESS")

    # Preserve existing trained models.

    model_hashes = {

        path: file_hash(path)

        for path in (
            BASE / "models"
        ).rglob("*.joblib")
    }

    # Execute validation tests.

    tests = run_tests(rules)

    print("\nPROFILE VALIDATION TESTS")

    for test in tests:

        print(
            test["test"],
            ":",
            test["status"]
        )

    passed = sum(
        test["status"] == "PASS"
        for test in tests
    )

    failed = len(tests) - passed

    save_json(
        tests,
        REPORT_DIR /
        "patient_profile_validation_tests.json"
    )

    if failed:
        raise ValueError(
            "Patient profile validation tests failed"
        )

    # Generate synthetic demonstration profile.

    profile = create_patient_profile(
        DEMO_PATIENT,
        rules
    )

    profile_file = (
        PROFILE_DIR /
        "demo_patient_profile.json"
    )

    input_file = (
        PROFILE_DIR /
        "demo_patient_input.json"
    )

    save_json(DEMO_PATIENT, input_file)

    save_json(profile, profile_file)

    print("\nPATIENT PROFILE INFORMATION")

    print(
        "Patient ID:",
        profile["patient_id"]
    )

    print(
        "Age:",
        profile["demographics"]["age"]
    )

    print(
        "Age group:",
        profile["demographics"]["age_group"]
    )

    print(
        "BMI:",
        profile["body_measurements"]["bmi"]
    )

    print(
        "Supported conditions:",
        profile["health_information"]
        ["supported_conditions"]
    )

    print(
        "Allergies:",
        profile["allergy_information"]
        ["allergies"]
    )

    print(
        "Required nutrients:",
        profile["nutrition_requirements"]
        ["required_nutrients"]
    )

    # Verify trained models remain unchanged.

    models_unchanged = all(

        path.is_file()

        and file_hash(path) == old_hash

        for path, old_hash in model_hashes.items()
    )

    if not models_unchanged:
        raise ValueError(
            "Model integrity verification failed"
        )

    # Final summary.

    summary = {

        "project": "NutriCare AI",

        "step": 36,

        "patient_id": profile["patient_id"],

        "demo_patient": True,

        "patient_profile_created": True,

        "input_validation": "SUCCESS",

        "bmi_calculation": "SUCCESS",

        "age_group_mapping": "SUCCESS",

        "disease_mapping": "SUCCESS",

        "allergy_mapping": "SUCCESS",

        "multiple_condition_handling": "ENABLED",

        "missing_optional_values_preserved": True,

        "validation_tests": len(tests),

        "validation_tests_passed": passed,

        "validation_tests_failed": failed,

        "model_files_checked": len(model_hashes),

        "model_files_unchanged": (
            models_unchanged
            if model_hashes
            else "NOT CHECKED"
        ),

        "model_retraining": False,

        "automatic_diagnosis": False,

        "automatic_calorie_prescription": False,

        "ml_feature_alignment": "PENDING",

        "nutrition_verification": "PENDING",

        "allergen_verification": "PENDING",

        "doctor_approval": "PENDING",

        "fresh_independent_holdout": "PENDING",

        "clinical_validation": "PENDING",

        "clinical_deployment": "NOT APPROVED",

        "profile_file": str(profile_file),

        "engine_status": "SUCCESS"
    }

    save_json(
        summary,
        REPORT_DIR /
        "patient_profile_summary.json"
    )

    print("\n" + "=" * 70)

    print(
        "FINAL PATIENT NUTRITION PROFILE SUMMARY"
    )

    print("=" * 70)

    for key, value in summary.items():

        label = key.replace("_", " ").capitalize()

        print(f"{label}: {value}")

    print("\nProfile saved:", profile_file)

    print("Reports saved:", REPORT_DIR)

    print("\n" + "=" * 70)

    print(
        "PATIENT NUTRITION PROFILE COMPLETED"
    )

    print("=" * 70)


# ==========================================================
# 9. EXECUTE MAIN FUNCTION
# ==========================================================

if __name__ == "__main__":
    main()
