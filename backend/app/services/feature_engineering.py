"""Feature engineering and contract validation for NutriCare AI ML models.

Exact feature names are sourced from the deployed ML server's /models/*
metadata. Joblib pipeline files are not present in this repository, so
encoder.categories_ and numeric imputation statistics must be extracted in
the ML training repository.

No historical data is fabricated and no arbitrary defaults are assigned to
missing features.
"""

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

from app.models import DietSurvey, HealthSurvey

FOOD_FEATURE_NAMES: tuple[str, ...] = (
    "age",
    "calculated_bmi",
    "recorded_condition_count",
    "condition_status_unknown",
    "has_hypertension",
    "has_type2_diabetes",
    "has_high_cholesterol",
    "has_prediabetes",
    "has_anemia",
    "has_obesity",
    "has_lactose_intolerance",
    "has_pcos",
    "has_ibs",
    "has_thyroid",
    "has_gluten_intolerance",
    "hour_sin",
    "hour_cos",
    "gender",
    "activity_level",
    "fitness_goal",
    "dietary_restrictions",
    "allergies",
    "cuisine_preferences",
    "dish_name",
    "cuisine_type",
    "context_time_of_day",
    "context_day",
    "context_season",
)

COMPLIANCE_FEATURE_NAMES: tuple[str, ...] = (
    "health_compliance_rate",
    "previous_week_compliance",
    "weekly_compliance_change",
    "compliance_rolling_3weeks",
    "compliance_rolling_4weeks",
    "compliance_std_4weeks",
    "month",
    "week_of_year",
)

HEALTH_FEATURE_NAMES: tuple[str, ...] = (
    "current_bmi",
    "bmi_change",
    "condition_severity_change",
    "nutritional_gap_score",
    "compliance_rate",
    "compliance_improvement",
    "previous_quarter_bmi",
    "previous_quarter_compliance",
    "quarterly_bmi_difference",
    "quarterly_compliance_difference",
    "bmi_rolling_2quarters",
    "compliance_rolling_2quarters",
    "quarter",
    "health_trend",
)

MODEL_FEATURE_MAP: dict[str, tuple[str, ...]] = {
    "food_recommendation": FOOD_FEATURE_NAMES,
    "dietary_compliance": COMPLIANCE_FEATURE_NAMES,
    "health_trend": HEALTH_FEATURE_NAMES,
}

FEATURE_GAP_REPORT: dict[str, Any] = {
    "available_from_surveys": [
        "age",
        "gender",
        "calculated_bmi (derived from height_cm, weight_kg)",
        "current_bmi (derived from height_cm, weight_kg)",
        "recorded_condition_count (derived from diagnosed_conditions)",
        "condition_status_unknown (derived from diagnosed_conditions)",
        "has_* condition flags (derived from diagnosed_conditions)",
        "activity_level",
        "dietary_restrictions",
        "allergies",
    ],
    "requires_additional_patient_input": [
        "fitness_goal",
        "cuisine_preferences",
    ],
    "requires_candidate_dish_and_context": [
        "dish_name",
        "cuisine_type",
        "context_time_of_day",
        "context_day",
        "context_season",
        "hour_sin",
        "hour_cos",
    ],
    "requires_weekly_history": [
        "health_compliance_rate",
        "previous_week_compliance",
        "weekly_compliance_change",
        "compliance_rolling_3weeks",
        "compliance_rolling_4weeks",
        "compliance_std_4weeks",
        "month",
        "week_of_year",
    ],
    "requires_quarterly_history": [
        "bmi_change",
        "condition_severity_change",
        "nutritional_gap_score",
        "compliance_rate",
        "compliance_improvement",
        "previous_quarter_bmi",
        "previous_quarter_compliance",
        "quarterly_bmi_difference",
        "quarterly_compliance_difference",
        "bmi_rolling_2quarters",
        "compliance_rolling_2quarters",
        "quarter",
        "health_trend",
    ],
    "requires_joblib_metadata": (
        "Joblib pipeline files are not stored in this repository; "
        "encoder.categories_ and numeric imputation statistics must be "
        "extracted in the ML training repository."
    ),
}

_CONDITION_ALIASES: dict[str, tuple[str, ...]] = {
    "has_hypertension": ("hypertension", "high blood pressure"),
    "has_type2_diabetes": ("type 2 diabetes", "type2 diabetes", "diabetes mellitus"),
    "has_high_cholesterol": ("high cholesterol", "hyperlipidemia", "cholesterol"),
    "has_prediabetes": ("prediabetes", "pre-diabetes"),
    "has_anemia": ("anemia", "anaemia"),
    "has_obesity": ("obesity", "obese"),
    "has_lactose_intolerance": ("lactose intolerance",),
    "has_pcos": ("pcos", "polycystic ovary syndrome"),
    "has_ibs": ("ibs", "irritable bowel syndrome"),
    "has_thyroid": ("thyroid", "hypothyroidism", "hyperthyroidism"),
    "has_gluten_intolerance": ("gluten intolerance", "celiac", "coeliac"),
}

_CATEGORICAL_METADATA_PATH = (
    Path(__file__).resolve().parents[2] / "complete_categorical_values.json"
)


@lru_cache(maxsize=1)
def load_categorical_metadata() -> dict[str, Any]:
    """Load fitted OneHotEncoder category metadata from complete_categorical_values.json."""
    if not _CATEGORICAL_METADATA_PATH.exists():
        return {"models": {}}
    return json.loads(_CATEGORICAL_METADATA_PATH.read_text(encoding="utf-8"))


def _get_model_categorical_specs(model_name: str) -> dict[str, dict[str, Any]]:
    metadata = load_categorical_metadata()
    model_entry = metadata.get("models", {}).get(model_name, {})
    return model_entry.get("categorical_features", {})


def _validate_categorical_value(
    field: str,
    val: Any,
    spec: dict[str, Any],
) -> str:
    """Validate a categorical value against fitted OneHotEncoder metadata.

    Aligned with ML reference prediction.py prepare_input():
    - Rejects non-string or blank values.
    - Rejects case-sensitive mismatches against fitted categories (without silently rewriting).
    - Rejects unknown categories not present in fitted encoder.categories_.
    """
    if not isinstance(val, str) or not val.strip():
        raise FeatureValidationError(
            missing_fields=[field],
            detail=f"Invalid input type for categorical feature '{field}': expected non-empty string",
        )

    accepted = spec.get("accepted_fitted_values", [])
    if val in accepted:
        return val

    lower_map = {str(item).lower(): str(item) for item in accepted}
    if val.lower() in lower_map:
        raise FeatureValidationError(
            missing_fields=[field],
            detail=(
                f"Case-sensitive mismatch for '{field}': received '{val}', "
                f"expected exact fitted casing '{lower_map[val.lower()]}'"
            ),
        )

    raise FeatureValidationError(
        missing_fields=[field],
        detail=f"Unknown category '{val}' is not accepted for '{field}'",
    )


NUMERIC_RANGES: dict[str, tuple[float, float]] = {
    # Food model
    "recorded_condition_count": (0, 11),
    "condition_status_unknown": (0, 1),
    "hour_sin": (-1, 1),
    "hour_cos": (-1, 1),
    # Compliance model
    "health_compliance_rate": (0, 1),
    "previous_week_compliance": (0, 1),
    "weekly_compliance_change": (-1, 1),
    "compliance_rolling_3weeks": (0, 1),
    "compliance_rolling_4weeks": (0, 1),
    "compliance_std_4weeks": (0, 1),
    "month": (1, 12),
    "week_of_year": (1, 53),
    # Health model
    "compliance_rate": (0, 1),
    "previous_quarter_compliance": (0, 1),
    "quarterly_compliance_difference": (-1, 1),
    "compliance_rolling_2quarters": (0, 1),
    "quarter": (1, 4),
}

INTEGER_FEATURES: frozenset[str] = frozenset({
    "recorded_condition_count",
    "condition_status_unknown",
    "month",
    "week_of_year",
    "quarter",
})

POSITIVE_FEATURES: frozenset[str] = frozenset({
    "age",
    "calculated_bmi",
    "current_bmi",
    "previous_quarter_bmi",
    "bmi_rolling_2quarters",
})

NULLABLE_NUMERIC_FEATURES: frozenset[str] = frozenset({
    # Unknown recorded condition history
    "recorded_condition_count",
    # Missing weekly history
    "previous_week_compliance",
    "weekly_compliance_change",
    "compliance_rolling_3weeks",
    "compliance_rolling_4weeks",
    "compliance_std_4weeks",
    # Missing quarterly history
    "previous_quarter_bmi",
    "previous_quarter_compliance",
    "quarterly_bmi_difference",
    "quarterly_compliance_difference",
    "bmi_rolling_2quarters",
    "compliance_rolling_2quarters",
})


class FeatureValidationError(Exception):
    """Raised when required patient survey records, history, or features are missing/invalid."""

    def __init__(self, missing_fields: list[str], detail: str):
        self.missing_fields = missing_fields
        self.detail = detail
        super().__init__(detail)


def calculate_bmi(height_cm: float, weight_kg: float) -> float:
    """Compute BMI = weight_kg / (height_m ** 2) from verified anthropometric inputs."""
    if height_cm <= 0 or weight_kg <= 0:
        raise FeatureValidationError(
            missing_fields=["health_survey.height_cm", "health_survey.weight_kg"],
            detail="height_cm and weight_kg must be positive to calculate BMI",
        )
    height_m = float(height_cm) / 100.0
    return round(float(weight_kg) / (height_m * height_m), 2)


def extract_condition_flags(diagnosed_conditions: Optional[list[str]]) -> dict[str, Optional[int]]:
    """Derive condition count, unknown flag, and 11 condition flags without fabricating data.

    When diagnosed_conditions is None, recorded_condition_count is preserved as None
    so the ML pipeline's median SimpleImputer (add_indicator=True) handles missingness.
    """
    if diagnosed_conditions is None:
        flags = {key: 0 for key in _CONDITION_ALIASES}
        return {
            "recorded_condition_count": None,
            "condition_status_unknown": 1,
            **flags,
        }

    normalized = [
        c.strip().lower()
        for c in diagnosed_conditions
        if isinstance(c, str) and c.strip() and c.strip().lower() != "none"
    ]
    flags: dict[str, int] = {}
    for flag_name, aliases in _CONDITION_ALIASES.items():
        flags[flag_name] = int(
            any(alias in cond for cond in normalized for alias in aliases)
        )

    return {
        "recorded_condition_count": len(normalized),
        "condition_status_unknown": 0,
        **flags,
    }


def _require_health_survey(health_survey: Optional[HealthSurvey]) -> HealthSurvey:
    if health_survey is None:
        raise FeatureValidationError(
            missing_fields=["health_survey"],
            detail="Patient health survey is required before feature mapping",
        )
    missing: list[str] = []
    if health_survey.age is None:
        missing.append("health_survey.age")
    if not health_survey.gender:
        missing.append("health_survey.gender")
    if health_survey.height_cm is None:
        missing.append("health_survey.height_cm")
    if health_survey.weight_kg is None:
        missing.append("health_survey.weight_kg")
    if missing:
        raise FeatureValidationError(
            missing_fields=missing,
            detail=f"Missing required health survey fields: {', '.join(missing)}",
        )
    return health_survey


def _require_diet_survey(diet_survey: Optional[DietSurvey]) -> DietSurvey:
    if diet_survey is None:
        raise FeatureValidationError(
            missing_fields=["diet_survey"],
            detail="Patient dietary survey is required before feature mapping",
        )
    missing: list[str] = []
    if not diet_survey.food_preference:
        missing.append("diet_survey.food_preference")
    if diet_survey.meals_per_day is None:
        missing.append("diet_survey.meals_per_day")
    if diet_survey.water_intake_ml is None:
        missing.append("diet_survey.water_intake_ml")
    if missing:
        raise FeatureValidationError(
            missing_fields=missing,
            detail=f"Missing required dietary survey fields: {', '.join(missing)}",
        )
    return diet_survey


def _is_nullable_numeric(field: str) -> bool:
    return field in NULLABLE_NUMERIC_FEATURES or field.startswith("has_")


def _ensure_complete_features(
    assembled: dict[str, Any],
    expected: tuple[str, ...],
    model_label: str,
) -> dict[str, Any]:
    missing = [
        name
        for name in expected
        if name not in assembled or (assembled[name] is None and not _is_nullable_numeric(name))
    ]
    if missing:
        raise FeatureValidationError(
            missing_fields=missing,
            detail=(
                f"Cannot build complete {model_label} payload; missing required "
                f"fields: {', '.join(missing)}"
            ),
        )
    return {name: assembled[name] for name in expected}


def build_food_features(
    health_survey: Optional[HealthSurvey],
    diet_survey: Optional[DietSurvey],
    extra_features: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Map verified survey fields for the 28-feature Food Recommendation model.

    Raises FeatureValidationError if patient goals, cuisine preferences, or
    candidate dish/context features are not supplied.
    """
    hs = _require_health_survey(health_survey)
    ds = _require_diet_survey(diet_survey)

    assembled: dict[str, Any] = {
        "age": hs.age,
        "calculated_bmi": calculate_bmi(float(hs.height_cm), float(hs.weight_kg)),
        **extract_condition_flags(hs.diagnosed_conditions),
        "gender": hs.gender,
        "activity_level": hs.activity_level,
        "dietary_restrictions": ", ".join(ds.dietary_restrictions or []),
        "allergies": ", ".join(ds.allergies or []),
    }
    if extra_features:
        assembled.update(extra_features)

    return _ensure_complete_features(assembled, FOOD_FEATURE_NAMES, "food_recommendation")


def build_compliance_features(
    health_survey: Optional[HealthSurvey],
    diet_survey: Optional[DietSurvey],
    extra_features: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Map features for the 8-feature Dietary Compliance model.

    Raises FeatureValidationError when weekly historical compliance records
    are unavailable.
    """
    _require_health_survey(health_survey)
    _require_diet_survey(diet_survey)

    assembled: dict[str, Any] = {}
    if extra_features:
        assembled.update(extra_features)

    return _ensure_complete_features(
        assembled,
        COMPLIANCE_FEATURE_NAMES,
        "dietary_compliance",
    )


def build_health_features(
    health_survey: Optional[HealthSurvey],
    diet_survey: Optional[DietSurvey] = None,
    extra_features: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Map features for the 14-feature Health Trend model.

    Raises FeatureValidationError when quarterly historical records are unavailable.
    """
    hs = _require_health_survey(health_survey)

    assembled: dict[str, Any] = {
        "current_bmi": calculate_bmi(float(hs.height_cm), float(hs.weight_kg)),
    }
    if extra_features:
        assembled.update(extra_features)

    return _ensure_complete_features(assembled, HEALTH_FEATURE_NAMES, "health_trend")


def build_all_features(
    health_survey: Optional[HealthSurvey],
    diet_survey: Optional[DietSurvey],
    extra_features: Optional[dict[str, dict[str, Any]]] = None,
) -> dict[str, dict[str, Any]]:
    """Build verified payloads for all 3 models under /predict/all."""
    extras = extra_features or {}
    return {
        "food": build_food_features(health_survey, diet_survey, extras.get("food")),
        "compliance": build_compliance_features(
            health_survey, diet_survey, extras.get("compliance")
        ),
        "health": build_health_features(
            health_survey, diet_survey, extras.get("health")
        ),
    }


def _validate_numeric_value(field: str, value: Any) -> Optional[float | int]:
    """Validate a single numeric feature against ML reference prediction.py rules."""
    if value is None:
        if _is_nullable_numeric(field):
            return None
        raise FeatureValidationError(
            missing_fields=[field],
            detail=f"'{field}' cannot be null",
        )

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise FeatureValidationError(
            missing_fields=[field],
            detail=f"Invalid numeric type for '{field}': '{field}' must be numeric",
        )

    try:
        number = float(value)
    except (ValueError, OverflowError):
        raise FeatureValidationError(
            missing_fields=[field],
            detail=f"Invalid numeric value for '{field}'",
        )

    if not math.isfinite(number):
        raise FeatureValidationError(
            missing_fields=[field],
            detail=f"'{field}' must be finite",
        )

    if field.startswith("has_") and number not in (0, 1):
        raise FeatureValidationError(
            missing_fields=[field],
            detail=f"Invalid binary indicator for '{field}': expected 0 or 1",
        )

    if field in POSITIVE_FEATURES and number <= 0:
        raise FeatureValidationError(
            missing_fields=[field],
            detail=f"Invalid value for '{field}': '{field}' must be positive",
        )

    if field in INTEGER_FEATURES and not number.is_integer():
        raise FeatureValidationError(
            missing_fields=[field],
            detail=f"Invalid value for '{field}': '{field}' must be an integer",
        )

    if field in NUMERIC_RANGES:
        minimum, maximum = NUMERIC_RANGES[field]
        if not minimum <= number <= maximum:
            raise FeatureValidationError(
                missing_fields=[field],
                detail=(
                    f"Numeric value out of range for '{field}': "
                    f"expected between {minimum} and {maximum}, got {value}"
                ),
            )

    return value


def _validate_single_model_features(
    model_name: str,
    features: Any,
) -> dict[str, Any]:
    if not isinstance(features, dict) or not features:
        raise FeatureValidationError(
            missing_fields=[model_name],
            detail=f"Feature payload for {model_name} must be a non-empty object",
        )

    expected = MODEL_FEATURE_MAP[model_name]
    missing = [name for name in expected if name not in features]
    if missing:
        raise FeatureValidationError(
            missing_fields=missing,
            detail=f"Missing required {model_name} features: {', '.join(missing)}",
        )

    cat_specs = _get_model_categorical_specs(model_name)
    for field, spec in cat_specs.items():
        _validate_categorical_value(field, features[field], spec)

    for field in expected:
        if field in cat_specs:
            continue
        _validate_numeric_value(field, features[field])

    return {name: features[name] for name in expected}


def validate_synthetic_features(
    model_name: str,
    features: Any,
) -> dict[str, Any]:
    """Validate synthetic feature payloads against exact ML model contracts."""
    if model_name == "combined_all":
        if not isinstance(features, dict):
            raise FeatureValidationError(
                missing_fields=["food", "compliance", "health"],
                detail="Combined prediction requires food, compliance, and health feature objects",
            )
        missing_sections = [
            section for section in ("food", "compliance", "health") if section not in features
        ]
        if missing_sections:
            raise FeatureValidationError(
                missing_fields=missing_sections,
                detail=f"Combined prediction missing sections: {', '.join(missing_sections)}",
            )
        return {
            "food": _validate_single_model_features("food_recommendation", features["food"]),
            "compliance": _validate_single_model_features(
                "dietary_compliance", features["compliance"]
            ),
            "health": _validate_single_model_features("health_trend", features["health"]),
        }

    return _validate_single_model_features(model_name, features)
