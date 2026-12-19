import math
import re

from datetime import datetime, timezone


class PatientProfileError(ValueError):
    pass


def normalize(value):
    return re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower()).strip("_")


def validate_number(value, field, minimum, maximum, required=False):
    if value is None or value == "":
        if required:
            raise PatientProfileError(f"Missing required field: {field}")
        return None
    if isinstance(value, bool):
        raise PatientProfileError(f"Invalid numeric value: {field}")
    try:
        number = float(value)
    except (TypeError, ValueError) as error:
        raise PatientProfileError(f"Invalid numeric value: {field}") from error
    if not math.isfinite(number):
        raise PatientProfileError(f"Non-finite numeric value: {field}")
    if number < minimum or number > maximum:
        raise PatientProfileError(
            f"{field} outside supported range {minimum}-{maximum}"
        )
    return number


def validate_list(value, field, required=False):
    if value is None:
        if required:
            raise PatientProfileError(f"Missing required field: {field}")
        return []
    if not isinstance(value, list):
        raise PatientProfileError(f"{field} must be a list")
    cleaned = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise PatientProfileError(f"Invalid list item: {field}")
        cleaned.append(item.strip())
    return cleaned


def validate_mapping(value, field, required=False):
    if value is None:
        if required:
            raise PatientProfileError(f"Missing required field: {field}")
        return {}
    if not isinstance(value, dict):
        raise PatientProfileError(f"{field} must be an object")
    return value


def calculate_bmi(weight_kg, height_cm):
    height_m = height_cm / 100.0
    if height_m <= 0:
        raise PatientProfileError("height_cm must be greater than zero")
    return round(weight_kg / (height_m * height_m), 2)


def process_patient_profile(patient):
    if not isinstance(patient, dict):
        raise PatientProfileError("Patient profile must be an object")

    patient_identifier = patient.get("patient_identifier")
    if not isinstance(patient_identifier, str) or not patient_identifier.strip():
        raise PatientProfileError("Missing required field: patient_identifier")

    age = validate_number(
        patient.get("age"),
        "age",
        0,
        120,
        required=True,
    )
    height_cm = validate_number(
        patient.get("height_cm"),
        "height_cm",
        30,
        250,
        required=True,
    )
    weight_kg = validate_number(
        patient.get("weight_kg"),
        "weight_kg",
        1,
        500,
        required=True,
    )

    diagnosed_conditions = validate_list(
        patient.get("diagnosed_conditions"),
        "diagnosed_conditions",
        required=True,
    )
    if not diagnosed_conditions:
        raise PatientProfileError(
            "diagnosed_conditions must contain at least one condition"
        )

    profile = {
        "patient_identifier": patient_identifier.strip(),
        "age": age,
        "gender_or_sex": patient.get("gender_or_sex"),
        "height_cm": height_cm,
        "weight_kg": weight_kg,
        "waist_cm": validate_number(
            patient.get("waist_cm"),
            "waist_cm",
            20,
            300,
        ),
        "diagnosed_conditions": diagnosed_conditions,
        "disease_severity_or_stage": patient.get(
            "disease_severity_or_stage"
        ),
        "laboratory_values": validate_mapping(
            patient.get("laboratory_values"),
            "laboratory_values",
        ),
        "current_medications": validate_list(
            patient.get("current_medications"),
            "current_medications",
        ),
        "treatment_information": validate_mapping(
            patient.get("treatment_information"),
            "treatment_information",
        ),
        "allergies": validate_list(
            patient.get("allergies"),
            "allergies",
        ),
        "food_intolerances": validate_list(
            patient.get("food_intolerances"),
            "food_intolerances",
        ),
        "dietary_preferences": validate_list(
            patient.get("dietary_preferences"),
            "dietary_preferences",
        ),
        "activity_level": patient.get("activity_level"),
        "sleep_duration_hours": validate_number(
            patient.get("sleep_duration_hours"),
            "sleep_duration_hours",
            0,
            24,
        ),
        "water_intake_liters": validate_number(
            patient.get("water_intake_liters"),
            "water_intake_liters",
            0,
            20,
        ),
        "smoking_status": patient.get("smoking_status"),
        "alcohol_consumption": patient.get("alcohol_consumption"),
        "health_goals": validate_list(
            patient.get("health_goals"),
            "health_goals",
        ),
        "food_budget": validate_mapping(
            patient.get("food_budget"),
            "food_budget",
        ),
        "cuisine_preference": validate_list(
            patient.get("cuisine_preference"),
            "cuisine_preference",
        ),
        "current_food_structure": validate_mapping(
            patient.get("current_food_structure"),
            "current_food_structure",
        ),
    }

    missing_information = []
    optional_fields = [
        "gender_or_sex",
        "waist_cm",
        "disease_severity_or_stage",
        "laboratory_values",
        "current_medications",
        "treatment_information",
        "allergies",
        "food_intolerances",
        "dietary_preferences",
        "activity_level",
        "sleep_duration_hours",
        "water_intake_liters",
        "smoking_status",
        "alcohol_consumption",
        "health_goals",
        "food_budget",
        "cuisine_preference",
        "current_food_structure",
    ]
    for field in optional_fields:
        value = profile[field]
        if value in (None, "", [], {}):
            missing_information.append(field)

    return {
        "profile": profile,
        "bmi": {
            "value": calculate_bmi(weight_kg, height_cm),
            "interpretation": "Descriptive measurement only; not a diagnosis.",
        },
        "missing_information": missing_information,
        "review_required": bool(missing_information),
        "processed_at": datetime.now(timezone.utc).isoformat(),
        "status": "PROFILE_PROCESSED",
    }
