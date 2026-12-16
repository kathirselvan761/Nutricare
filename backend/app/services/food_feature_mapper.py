"""Survey-to-ML feature mapping layer for the 28-feature Food Recommendation model.

Converts Android/PostgreSQL HealthSurvey, DietSurvey, PatientPreference, and
candidate dish/context inputs into the exact 28-feature Food Recommendation
contract verified against complete_categorical_values.json and prediction.py.

Rejects unsupported values rather than silently inventing replacements, and
preserves permitted nullable numeric fields (e.g. recorded_condition_count=None).
"""

import ast
import math
from typing import Any, Optional

from app.models import DietSurvey, HealthSurvey
from app.services.feature_engineering import (
    FOOD_FEATURE_NAMES,
    FeatureValidationError,
    _get_model_categorical_specs,
    calculate_bmi,
    extract_condition_flags,
    validate_synthetic_features,
)

_DIETARY_RESTRICTION_ALIASES: dict[str, str] = {
    "vegetarian": "vegetarian",
    "veg": "vegetarian",
    "gluten-free": "no_gluten",
    "gluten free": "no_gluten",
    "no gluten": "no_gluten",
    "no_gluten": "no_gluten",
    "dairy-free": "no_dairy",
    "dairy free": "no_dairy",
    "no dairy": "no_dairy",
    "no_dairy": "no_dairy",
    "low-sodium": "low_sodium",
    "low sodium": "low_sodium",
    "low_sodium": "low_sodium",
    "low-gi": "low_gi",
    "low gi": "low_gi",
    "low_gi": "low_gi",
    "halal": "halal",
    "jain": "jain",
    "no beef": "no_beef",
    "no_beef": "no_beef",
    "no onion garlic": "no_onion_garlic",
    "no_onion_garlic": "no_onion_garlic",
    "no root vegetables": "no_root_vegetables",
    "no_root_vegetables": "no_root_vegetables",
    "low fiber trigger": "low_fiber_trigger",
    "low-fiber-trigger": "low_fiber_trigger",
    "low_fiber_trigger": "low_fiber_trigger",
}

_ALLERGY_ALIASES: dict[str, str] = {
    "eggs": "eggs",
    "egg": "eggs",
    "fish": "fish",
    "gluten": "gluten",
    "milk": "milk",
    "dairy": "milk",
    "mustard": "mustard",
    "peanuts": "peanuts",
    "peanut": "peanuts",
    "shellfish": "shellfish",
    "tree nuts": "tree_nuts",
    "tree_nuts": "tree_nuts",
    "unknown": "unknown",
}

_WEEKDAY_NAME_MAP: dict[str, str] = {
    "monday": "0",
    "mon": "0",
    "tuesday": "1",
    "tue": "1",
    "wednesday": "2",
    "wed": "2",
    "thursday": "3",
    "thu": "3",
    "friday": "4",
    "fri": "4",
    "saturday": "5",
    "sat": "5",
    "sunday": "6",
    "sun": "6",
}


def _accepted_values(field: str) -> list[str]:
    specs = _get_model_categorical_specs("food_recommendation")
    return [str(v) for v in specs.get(field, {}).get("accepted_fitted_values", [])]


def _normalize_snake(value: str) -> str:
    return "_".join(value.strip().lower().replace("-", " ").split())


def map_gender(raw_gender: Optional[str]) -> str:
    if not isinstance(raw_gender, str) or not raw_gender.strip():
        raise FeatureValidationError(["gender"], "gender is required for Food mapping")
    normalized = raw_gender.strip().lower()
    if normalized not in _accepted_values("gender"):
        raise FeatureValidationError(
            ["gender"],
            f"Unsupported gender '{raw_gender}'; expected one of {_accepted_values('gender')}",
        )
    return normalized


def map_activity_level(raw_activity: Optional[str]) -> str:
    if not isinstance(raw_activity, str) or not raw_activity.strip():
        raise FeatureValidationError(["activity_level"], "activity_level is required for Food mapping")
    normalized = _normalize_snake(raw_activity)
    if normalized not in _accepted_values("activity_level"):
        raise FeatureValidationError(
            ["activity_level"],
            f"Unsupported activity_level '{raw_activity}'; expected one of {_accepted_values('activity_level')}",
        )
    return normalized


def map_fitness_goal(raw_goal: Optional[str]) -> str:
    if not isinstance(raw_goal, str) or not raw_goal.strip():
        raise FeatureValidationError(["fitness_goal"], "fitness_goal is required for Food mapping")
    normalized = _normalize_snake(raw_goal)
    if normalized not in _accepted_values("fitness_goal"):
        raise FeatureValidationError(
            ["fitness_goal"],
            f"Unsupported fitness_goal '{raw_goal}'; expected one of {_accepted_values('fitness_goal')}",
        )
    return normalized


def _match_pipe_combination(
    field: str,
    raw_items: Optional[list[str] | str],
    alias_map: dict[str, str],
) -> str:
    if raw_items is None:
        raise FeatureValidationError([field], f"{field} is required for Food mapping")

    if isinstance(raw_items, str):
        items = [part.strip() for part in raw_items.replace(",", "|").split("|") if part.strip()]
    elif isinstance(raw_items, list):
        items = [str(part).strip() for part in raw_items if isinstance(part, str) and part.strip()]
    else:
        raise FeatureValidationError([field], f"Invalid type for {field}")

    if not items:
        raise FeatureValidationError([field], f"{field} cannot be empty; supply a verified category")

    mapped_tokens: list[str] = []
    for item in items:
        key = item.lower().strip()
        token = alias_map.get(key) or alias_map.get(_normalize_snake(key))
        if token is None:
            raise FeatureValidationError(
                [field],
                f"Unsupported {field} value '{item}'",
            )
        if token not in mapped_tokens:
            mapped_tokens.append(token)

    target_set = set(mapped_tokens)
    for fitted in _accepted_values(field):
        parts = fitted.split("|")
        if len(parts) == len(target_set) and set(parts) == target_set:
            return fitted

    raise FeatureValidationError(
        [field],
        f"Unsupported {field} combination {sorted(target_set)} not in fitted vocabulary",
    )


def map_dietary_restrictions(
    restrictions: Optional[list[str] | str],
    food_preference: Optional[str] = None,
) -> str:
    tokens: list[str] = []
    if isinstance(restrictions, str):
        tokens.extend([p.strip() for p in restrictions.replace(",", "|").split("|") if p.strip()])
    elif isinstance(restrictions, list):
        tokens.extend([str(p).strip() for p in restrictions if isinstance(p, str) and p.strip()])
    elif restrictions is not None:
        raise FeatureValidationError(["dietary_restrictions"], "Invalid dietary_restrictions type")

    if isinstance(food_preference, str) and food_preference.strip().lower() in ("vegetarian", "veg"):
        if not any(t.lower() in ("vegetarian", "veg") for t in tokens):
            tokens.append("vegetarian")

    return _match_pipe_combination("dietary_restrictions", tokens, _DIETARY_RESTRICTION_ALIASES)


def map_allergies(allergies: Optional[list[str] | str]) -> str:
    if allergies is None or (isinstance(allergies, list) and len(allergies) == 0):
        return "unknown"
    return _match_pipe_combination("allergies", allergies, _ALLERGY_ALIASES)


def map_cuisine_preferences(raw_prefs: Any) -> str:
    accepted = _accepted_values("cuisine_preferences")
    if isinstance(raw_prefs, str):
        stripped = raw_prefs.strip()
        if stripped in accepted:
            return stripped
        raise FeatureValidationError(
            ["cuisine_preferences"],
            "Unsupported cuisine_preferences string not in fitted vocabulary",
        )

    if isinstance(raw_prefs, dict):
        if not raw_prefs:
            raise FeatureValidationError(["cuisine_preferences"], "cuisine_preferences cannot be empty")
        normalized_dict = {_normalize_snake(str(k)): float(v) for k, v in raw_prefs.items()}
        for candidate in accepted:
            try:
                parsed = ast.literal_eval(candidate)
            except (ValueError, SyntaxError):
                continue
            if isinstance(parsed, dict) and parsed == normalized_dict:
                return candidate
        raise FeatureValidationError(
            ["cuisine_preferences"],
            "Weighted cuisine_preferences dictionary does not match fitted vocabulary",
        )

    raise FeatureValidationError(
        ["cuisine_preferences"],
        "cuisine_preferences requires a weighted dictionary or exact fitted category string",
    )


def get_verified_candidate_catalog() -> dict[str, list[str]]:
    """Return the verified dish_name and cuisine_type categories from fitted metadata."""
    return {
        "dish_names": _accepted_values("dish_name"),
        "cuisine_types": _accepted_values("cuisine_type"),
    }


def select_candidate_dish(dish_name: Optional[str], cuisine_type: Optional[str]) -> dict[str, str]:
    """Validate and return verified candidate dish_name and cuisine_type."""
    if not isinstance(dish_name, str) or not dish_name.strip():
        raise FeatureValidationError(["dish_name"], "dish_name is required")
    if not isinstance(cuisine_type, str) or not cuisine_type.strip():
        raise FeatureValidationError(["cuisine_type"], "cuisine_type is required")

    norm_dish = " ".join(dish_name.strip().lower().split())
    norm_cuisine = _normalize_snake(cuisine_type)

    if norm_dish not in _accepted_values("dish_name"):
        raise FeatureValidationError(
            ["dish_name"],
            f"Unsupported dish_name '{dish_name}' not in verified catalog",
        )
    if norm_cuisine not in _accepted_values("cuisine_type"):
        raise FeatureValidationError(
            ["cuisine_type"],
            f"Unsupported cuisine_type '{cuisine_type}' not in verified catalog",
        )
    return {"dish_name": norm_dish, "cuisine_type": norm_cuisine}


def map_context_time_of_day(hour_or_str: int | str) -> tuple[str, float, float]:
    """Map hour (7..23) to fitted context_time_of_day string plus cyclical hour_sin/hour_cos."""
    if isinstance(hour_or_str, bool):
        raise FeatureValidationError(["context_time_of_day"], "Invalid boolean for context_time_of_day")
    try:
        hour = int(str(hour_or_str).strip())
    except ValueError:
        raise FeatureValidationError(["context_time_of_day"], f"Invalid hour '{hour_or_str}'")

    hour_str = str(hour)
    if hour_str not in _accepted_values("context_time_of_day"):
        raise FeatureValidationError(
            ["context_time_of_day"],
            f"Unsupported context_time_of_day '{hour_or_str}'; expected one of {_accepted_values('context_time_of_day')}",
        )
    angle = 2.0 * math.pi * float(hour) / 24.0
    return hour_str, round(math.sin(angle), 6), round(math.cos(angle), 6)


def map_context_day(day_input: int | str) -> str:
    if isinstance(day_input, bool):
        raise FeatureValidationError(["context_day"], "Invalid boolean for context_day")
    raw = str(day_input).strip().lower()
    mapped = _WEEKDAY_NAME_MAP.get(raw, raw)
    if mapped not in _accepted_values("context_day"):
        raise FeatureValidationError(
            ["context_day"],
            f"Unsupported context_day '{day_input}'; expected '0'..'6' or weekday name",
        )
    return mapped


def map_context_season(season_input: Optional[str]) -> str:
    if not isinstance(season_input, str) or not season_input.strip():
        raise FeatureValidationError(["context_season"], "context_season is required")
    norm = _normalize_snake(season_input)
    if norm not in _accepted_values("context_season"):
        raise FeatureValidationError(
            ["context_season"],
            f"Unsupported context_season '{season_input}'; expected one of {_accepted_values('context_season')}",
        )
    return norm


def build_mapped_food_features(
    health_survey: Optional[HealthSurvey],
    diet_survey: Optional[DietSurvey],
    *,
    fitness_goal: Optional[str],
    cuisine_preferences: Any,
    dish_name: Optional[str],
    cuisine_type: Optional[str],
    context_time_of_day: int | str,
    context_day: int | str,
    context_season: Optional[str],
) -> dict[str, Any]:
    """Build and validate the exact 28-feature Food Recommendation payload from survey + dish context."""
    if health_survey is None:
        raise FeatureValidationError(["health_survey"], "Patient health survey is required")
    if diet_survey is None:
        raise FeatureValidationError(["diet_survey"], "Patient dietary survey is required")
    if health_survey.age is None:
        raise FeatureValidationError(["health_survey.age"], "health_survey.age is required")
    if health_survey.height_cm is None or health_survey.weight_kg is None:
        raise FeatureValidationError(
            ["health_survey.height_cm", "health_survey.weight_kg"],
            "health_survey.height_cm and weight_kg are required",
        )

    bmi = calculate_bmi(float(health_survey.height_cm), float(health_survey.weight_kg))
    condition_flags = extract_condition_flags(health_survey.diagnosed_conditions)
    candidate = select_candidate_dish(dish_name, cuisine_type)
    time_str, hour_sin, hour_cos = map_context_time_of_day(context_time_of_day)

    assembled: dict[str, Any] = {
        "age": health_survey.age,
        "calculated_bmi": bmi,
        **condition_flags,
        "hour_sin": hour_sin,
        "hour_cos": hour_cos,
        "gender": map_gender(health_survey.gender),
        "activity_level": map_activity_level(health_survey.activity_level),
        "fitness_goal": map_fitness_goal(fitness_goal),
        "dietary_restrictions": map_dietary_restrictions(
            diet_survey.dietary_restrictions,
            food_preference=diet_survey.food_preference,
        ),
        "allergies": map_allergies(diet_survey.allergies),
        "cuisine_preferences": map_cuisine_preferences(cuisine_preferences),
        "dish_name": candidate["dish_name"],
        "cuisine_type": candidate["cuisine_type"],
        "context_time_of_day": time_str,
        "context_day": map_context_day(context_day),
        "context_season": map_context_season(context_season),
    }

    validated = validate_synthetic_features("food_recommendation", assembled)
    assert tuple(validated.keys()) == FOOD_FEATURE_NAMES
    return validated
