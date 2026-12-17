import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.models import (
    DietSurvey,
    HealthSurvey,
    NutritionalAnalysisHistory,
    NutritionalFood,
    NutritionalSuggestion,
    NutritionalSuggestionItem,
    PatientFoodLog,
    PatientPreference,
    User,
)
from app.schemas.nutritional_engine import (
    NutritionalAnalysisResponse,
    NutritionalMealGroupResponse,
    NutritionalSuggestionItemResponse,
)

ENGINE_VERSION = "nutri-engine-1.0.0"

MEAL_CATEGORIES = (
    "Breakfast",
    "Morning Snack",
    "Lunch",
    "Evening Snack",
    "Dinner",
)

_DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "ifct_nutritional_foods.json"

_DIET_PREF_ALLOWED_FOOD_CATS: dict[str, set[str]] = {
    "vegan": {"Vegan"},
    "vegetarian": {"Vegan", "Vegetarian"},
    "eggetarian": {"Vegan", "Vegetarian", "Eggetarian"},
    "pescatarian": {"Vegan", "Vegetarian", "Eggetarian", "Pescatarian"},
    "non-vegetarian": {"Vegan", "Vegetarian", "Eggetarian", "Pescatarian", "Non-Vegetarian"},
}

_ALLERGEN_ALIASES: dict[str, set[str]] = {
    "dairy": {"milk", "dairy"},
    "milk": {"milk", "dairy"},
    "peanuts": {"peanuts", "peanut"},
    "peanut": {"peanuts", "peanut"},
    "eggs": {"eggs", "egg"},
    "egg": {"eggs", "egg"},
    "soy": {"soy", "soybean"},
    "wheat": {"wheat", "gluten"},
    "gluten": {"gluten", "wheat"},
    "shellfish": {"shellfish"},
    "tree nuts": {"tree_nuts", "almonds", "tree nuts"},
    "tree_nuts": {"tree_nuts", "almonds", "tree nuts"},
    "fish": {"fish", "rohu fish"},
    "mustard": {"mustard", "mustard seeds"},
}

_RESTRICTION_KEY_MAP: dict[str, str] = {
    "gluten-free": "gluten_free",
    "gluten_free": "gluten_free",
    "dairy-free": "dairy_free",
    "dairy_free": "dairy_free",
    "lactose-free": "lactose_free",
    "lactose_free": "lactose_free",
    "low-sodium": "low_sodium",
    "low_sodium": "low_sodium",
    "low-sugar": "low_sugar",
    "low_sugar": "low_sugar",
    "vegetarian": "vegetarian",
    "vegan": "vegan",
}


def ensure_verified_foods_seeded(db: Session) -> int:
    """Idempotently seed verified IFCT/USDA nutritional food items if not already present."""
    existing_codes = {
        row[0] for row in db.query(NutritionalFood.food_code).all()
    }
    raw_items = json.loads(_DATA_PATH.read_text(encoding="utf-8"))
    added = 0
    for item in raw_items:
        if item["food_code"] in existing_codes:
            continue
        db.add(
            NutritionalFood(
                food_code=item["food_code"],
                food_name=item["food_name"],
                food_category=item["food_category"],
                meal_categories=item["meal_categories"],
                cuisine=item["cuisine"],
                serving_size=item["serving_size"],
                calories=float(item["calories"]),
                protein_g=float(item["protein_g"]),
                carbs_g=float(item["carbs_g"]),
                fat_g=float(item["fat_g"]),
                fibre_g=float(item["fibre_g"]),
                sugar_g=float(item["sugar_g"]) if item.get("sugar_g") is not None else None,
                sodium_mg=float(item["sodium_mg"]) if item.get("sodium_mg") is not None else None,
                micronutrients=item.get("micronutrients"),
                ingredients=item["ingredients"],
                allergens=item["allergens"],
                dietary_category=item["dietary_category"],
                restrictions_supported=item["restrictions_supported"],
                data_source=item["data_source"],
                source_reference=item["source_reference"],
                verification_status=item.get("verification_status", "verified"),
            )
        )
        added += 1
    if added > 0:
        db.commit()
    return added


def _compute_bmi(height_cm: Optional[float], weight_kg: Optional[float]) -> Optional[float]:
    if height_cm is None or weight_kg is None:
        return None
    if height_cm <= 40.0 or height_cm > 250.0 or weight_kg <= 10.0 or weight_kg > 300.0:
        return None
    h_m = height_cm / 100.0
    return round(weight_kg / (h_m * h_m), 2)


def _normalize_allergens(raw_allergies: Optional[list[str]]) -> set[str]:
    tokens: set[str] = set()
    for item in raw_allergies or []:
        cleaned = item.strip().lower()
        if not cleaned or cleaned in ("none", "unknown", "no allergies"):
            continue
        tokens.update(_ALLERGEN_ALIASES.get(cleaned, {cleaned}))
    return tokens


def _normalize_restrictions(raw_restrictions: Optional[list[str]]) -> set[str]:
    keys: set[str] = set()
    for item in raw_restrictions or []:
        cleaned = item.strip().lower()
        if not cleaned or cleaned == "none":
            continue
        keys.add(_RESTRICTION_KEY_MAP.get(cleaned, cleaned.replace("-", "_").replace(" ", "_")))
    return keys


def _evaluate_food_eligibility(
    food: NutritionalFood,
    diet_pref_lower: Optional[str],
    patient_allergens: set[str],
    patient_restrictions: set[str],
) -> tuple[bool, Optional[str]]:
    # Strict safety: missing ingredient or allergen metadata -> never assume safe
    if not food.ingredients or not food.allergens:
        return False, "Missing ingredient or allergen metadata"

    food_allergen_tokens = {a.strip().lower() for a in food.allergens if a and a.strip()}
    food_ingredient_tokens = " ".join(i.strip().lower() for i in food.ingredients if i)

    if patient_allergens:
        if any(a in food_allergen_tokens for a in patient_allergens):
            return False, "Excluded due to recorded food allergy"
        if any(a in food_ingredient_tokens for a in patient_allergens):
            return False, "Excluded due to recorded ingredient allergy"

    if diet_pref_lower and diet_pref_lower in _DIET_PREF_ALLOWED_FOOD_CATS:
        allowed_cats = _DIET_PREF_ALLOWED_FOOD_CATS[diet_pref_lower]
        if food.dietary_category not in allowed_cats:
            return False, f"Excluded for {diet_pref_lower} preference"

    supported = {r.strip().lower() for r in (food.restrictions_supported or [])}
    for req in patient_restrictions:
        if req == "low_sodium" and (food.sodium_mg is None or food.sodium_mg > 300.0):
            return False, "Excluded for low-sodium restriction"
        if req == "low_sugar" and (food.sugar_g is None or food.sugar_g > 5.0):
            return False, "Excluded for low-sugar restriction"
        if req in ("gluten_free", "dairy_free", "lactose_free", "vegetarian", "vegan"):
            if req not in supported:
                return False, f"Excluded for {req.replace('_', '-')} restriction"

    return True, None


def _score_food(
    food: NutritionalFood,
    diet_pref_lower: Optional[str],
    fitness_goal_lower: Optional[str],
    preferred_cuisines: set[str],
    recorded_conditions: list[str],
) -> tuple[float, str, str, Optional[str]]:
    score = 50.0

    # Protein & fibre contribution (transparent nutritional density)
    score += min(food.protein_g * 1.2, 24.0)
    score += min(food.fibre_g * 1.8, 14.0)

    # Sodium & sugar moderation
    if food.sodium_mg is not None and food.sodium_mg <= 250.0:
        score += 4.0
    if food.sugar_g is not None and food.sugar_g <= 3.0:
        score += 3.0

    # Fitness goal alignment
    goal_note = ""
    if fitness_goal_lower:
        if "loss" in fitness_goal_lower or "weight" in fitness_goal_lower:
            if food.calories <= 280.0 and food.fibre_g >= 4.0:
                score += 6.0
                goal_note = "aligns with calorie-moderate, high-fibre weight management"
        elif "gain" in fitness_goal_lower or "muscle" in fitness_goal_lower:
            if food.protein_g >= 10.0:
                score += 7.0
                goal_note = "supports protein intake for strength/muscle goals"
        else:
            score += 3.0
            goal_note = "supports balanced daily macronutrient intake"

    # Cuisine preference alignment
    cuisine_lower = food.cuisine.strip().lower().replace(" ", "_")
    if preferred_cuisines and any(c in cuisine_lower or cuisine_lower in c for c in preferred_cuisines):
        score += 5.0

    # Review status & limitations
    active_conditions = [c for c in recorded_conditions if c.strip().lower() not in ("none", "")]
    limitations: Optional[str] = None
    if active_conditions:
        review_status = "requires_professional_review"
        limitations = (
            f"Patient has recorded condition(s) ({', '.join(active_conditions)}); "
            "clinician review is required to confirm portion and nutrient suitability."
        )
    else:
        review_status = "suitable_based_on_available_data"

    pref_label = diet_pref_lower.title() if diet_pref_lower else "recorded"
    reasons = [
        f"matches the patient's {pref_label} preference",
        "passed strict allergen and restriction filtering",
        f"provides {food.protein_g:.1f} g protein and {food.fibre_g:.1f} g fibre per serving ({food.serving_size})",
    ]
    if goal_note:
        reasons.append(goal_note)

    explanation = (
        f"Suggested because this food {', '.join(reasons)}, "
        f"with verified composition data from {food.data_source}."
    )
    return round(min(score, 99.0), 2), review_status, explanation, limitations


def generate_and_persist_nutritional_analysis(
    patient: User,
    requested_by_user_id: Optional[UUID],
    db: Session,
) -> NutritionalAnalysisResponse:
    """Analyze patient health & diet records, filter & rank verified foods, and persist results."""
    ensure_verified_foods_seeded(db)

    health_survey = (
        db.query(HealthSurvey)
        .filter(HealthSurvey.patient_id == patient.id)
        .order_by(HealthSurvey.created_at.desc())
        .first()
    )
    diet_survey = (
        db.query(DietSurvey)
        .filter(DietSurvey.patient_id == patient.id)
        .order_by(DietSurvey.created_at.desc())
        .first()
    )
    preferences = (
        db.query(PatientPreference)
        .filter(PatientPreference.patient_id == patient.id)
        .first()
    )
    food_log_count = (
        db.query(PatientFoodLog)
        .filter(PatientFoodLog.patient_id == patient.id)
        .count()
    )

    missing_fields: list[str] = []
    if health_survey is None:
        missing_fields.append("health_survey")
    else:
        if health_survey.age is None:
            missing_fields.append("age")
        if not health_survey.gender:
            missing_fields.append("gender")
        if health_survey.height_cm is None:
            missing_fields.append("height_cm")
        if health_survey.weight_kg is None:
            missing_fields.append("weight_kg")
        if not health_survey.activity_level:
            missing_fields.append("activity_level")

    if diet_survey is None:
        missing_fields.append("diet_survey")
    elif not diet_survey.food_preference:
        missing_fields.append("food_preference")

    if preferences is None or not preferences.fitness_goal:
        missing_fields.append("fitness_goal")

    height_val = float(health_survey.height_cm) if health_survey and health_survey.height_cm is not None else None
    weight_val = float(health_survey.weight_kg) if health_survey and health_survey.weight_kg is not None else None
    bmi = _compute_bmi(height_val, weight_val)

    if health_survey is None and diet_survey is None:
        data_completeness = "insufficient"
    elif missing_fields:
        data_completeness = "partial"
    else:
        data_completeness = "complete"

    diet_pref_lower = (
        diet_survey.food_preference.strip().lower()
        if diet_survey and diet_survey.food_preference
        else None
    )
    patient_allergens = _normalize_allergens(diet_survey.allergies if diet_survey else None)
    patient_restrictions = _normalize_restrictions(
        diet_survey.dietary_restrictions if diet_survey else None
    )
    recorded_conditions = list(health_survey.diagnosed_conditions or []) if health_survey else []
    fitness_goal = preferences.fitness_goal if preferences else None
    preferred_cuisines = {
        c.strip().lower().replace(" ", "_")
        for c in (preferences.cuisine_preferences or [])
        if c and c.strip()
    } if preferences else set()

    all_foods = db.query(NutritionalFood).filter(NutritionalFood.verification_status == "verified").all()

    excluded_reasons: set[str] = set()
    eligible_foods: list[NutritionalFood] = []
    for food in all_foods:
        ok, reason = _evaluate_food_eligibility(
            food=food,
            diet_pref_lower=diet_pref_lower,
            patient_allergens=patient_allergens,
            patient_restrictions=patient_restrictions,
        )
        if ok:
            eligible_foods.append(food)
        elif reason:
            excluded_reasons.add(reason)

    patient_summary: dict[str, Any] = {
        "age": health_survey.age if health_survey and health_survey.age is not None else "unknown",
        "gender": health_survey.gender if health_survey and health_survey.gender else "unknown",
        "height_cm": height_val if height_val is not None else "unknown",
        "weight_kg": weight_val if weight_val is not None else "unknown",
        "bmi": bmi if bmi is not None else "unknown",
        "activity_level": (
            health_survey.activity_level
            if health_survey and health_survey.activity_level
            else "unknown"
        ),
        "diagnosed_conditions": recorded_conditions if recorded_conditions else ["unknown"],
        "food_preference": (
            diet_survey.food_preference
            if diet_survey and diet_survey.food_preference
            else "unknown"
        ),
        "allergies": list(diet_survey.allergies or []) if diet_survey else ["unknown"],
        "dietary_restrictions": (
            list(diet_survey.dietary_restrictions or []) if diet_survey else ["unknown"]
        ),
        "fitness_goal": fitness_goal if fitness_goal else "unknown",
        "food_logs_recorded": food_log_count,
    }

    overall_review_status = (
        "insufficient_information"
        if data_completeness == "insufficient"
        else (
            "requires_professional_review"
            if (data_completeness == "partial" or any(c.lower() != "none" for c in recorded_conditions))
            else "suitable_based_on_available_data"
        )
    )

    now = datetime.now(timezone.utc)
    analysis = NutritionalAnalysisHistory(
        patient_id=patient.id,
        requested_by_user_id=requested_by_user_id,
        engine_version=ENGINE_VERSION,
        data_completeness=data_completeness,
        missing_fields=missing_fields,
        bmi=bmi,
        excluded_categories=sorted(excluded_reasons),
        summary=patient_summary,
        created_at=now,
    )
    db.add(analysis)
    db.flush()

    suggestion = NutritionalSuggestion(
        analysis_id=analysis.id,
        patient_id=patient.id,
        engine_version=ENGINE_VERSION,
        overall_review_status=overall_review_status,
        created_at=now,
    )
    db.add(suggestion)
    db.flush()

    meal_groups: list[NutritionalMealGroupResponse] = []
    for category in MEAL_CATEGORIES:
        cat_candidates = [
            f for f in eligible_foods if category in (f.meal_categories or [])
        ]
        scored: list[tuple[float, NutritionalFood, str, str, Optional[str]]] = []
        for food in cat_candidates:
            sc, r_status, expl, lim = _score_food(
                food=food,
                diet_pref_lower=diet_pref_lower,
                fitness_goal_lower=fitness_goal.lower() if fitness_goal else None,
                preferred_cuisines=preferred_cuisines,
                recorded_conditions=recorded_conditions,
            )
            if data_completeness == "insufficient":
                r_status = "insufficient_information"
            scored.append((sc, food, r_status, expl, lim))

        scored.sort(key=lambda tup: tup[0], reverse=True)
        top_items: list[NutritionalSuggestionItemResponse] = []
        for sc, food, r_status, expl, lim in scored[:3]:
            item_row = NutritionalSuggestionItem(
                suggestion_id=suggestion.id,
                food_id=food.id,
                meal_category=category,
                score=sc,
                review_status=r_status,
                explanation=expl,
                limitations=lim,
                data_source=food.data_source,
                created_at=now,
            )
            db.add(item_row)
            db.flush()
            top_items.append(
                NutritionalSuggestionItemResponse(
                    id=item_row.id,
                    food_id=food.id,
                    food_code=food.food_code,
                    food_name=food.food_name,
                    cuisine=food.cuisine,
                    serving_size=food.serving_size,
                    meal_category=category,
                    calories=food.calories,
                    protein_g=food.protein_g,
                    carbs_g=food.carbs_g,
                    fat_g=food.fat_g,
                    fibre_g=food.fibre_g,
                    sugar_g=food.sugar_g,
                    sodium_mg=food.sodium_mg,
                    dietary_category=food.dietary_category,
                    allergens=list(food.allergens or []),
                    ingredients=list(food.ingredients or []),
                    score=sc,
                    review_status=r_status,
                    explanation=expl,
                    limitations=lim,
                    data_source=food.data_source,
                    source_reference=food.source_reference,
                )
            )

        meal_groups.append(
            NutritionalMealGroupResponse(
                meal_category=category,
                items=top_items,
                empty_message=(
                    f"No verified {category} suggestion matches the patient's current filters."
                    if not top_items
                    else None
                ),
            )
        )

    db.commit()
    db.refresh(analysis)

    return NutritionalAnalysisResponse(
        analysis_id=analysis.id,
        suggestion_id=suggestion.id,
        patient_id=patient.id,
        engine_version=ENGINE_VERSION,
        data_completeness=data_completeness,
        missing_fields=missing_fields,
        bmi=bmi,
        excluded_categories=sorted(excluded_reasons),
        overall_review_status=overall_review_status,
        patient_summary=patient_summary,
        meal_groups=meal_groups,
        created_at=analysis.created_at,
    )


def get_latest_nutritional_analysis(
    patient: User,
    db: Session,
) -> Optional[NutritionalAnalysisResponse]:
    """Retrieve the latest persisted nutritional analysis and suggestions for a patient."""
    analysis = (
        db.query(NutritionalAnalysisHistory)
        .filter(NutritionalAnalysisHistory.patient_id == patient.id)
        .order_by(NutritionalAnalysisHistory.created_at.desc(), NutritionalAnalysisHistory.id.desc())
        .first()
    )
    if not analysis:
        return None

    suggestion = (
        db.query(NutritionalSuggestion)
        .filter(NutritionalSuggestion.analysis_id == analysis.id)
        .first()
    )
    if not suggestion:
        return None

    items = (
        db.query(NutritionalSuggestionItem, NutritionalFood)
        .join(NutritionalFood, NutritionalSuggestionItem.food_id == NutritionalFood.id)
        .filter(NutritionalSuggestionItem.suggestion_id == suggestion.id)
        .order_by(NutritionalSuggestionItem.score.desc())
        .all()
    )

    grouped: dict[str, list[NutritionalSuggestionItemResponse]] = {c: [] for c in MEAL_CATEGORIES}
    for item_row, food in items:
        grouped.setdefault(item_row.meal_category, []).append(
            NutritionalSuggestionItemResponse(
                id=item_row.id,
                food_id=food.id,
                food_code=food.food_code,
                food_name=food.food_name,
                cuisine=food.cuisine,
                serving_size=food.serving_size,
                meal_category=item_row.meal_category,
                calories=food.calories,
                protein_g=food.protein_g,
                carbs_g=food.carbs_g,
                fat_g=food.fat_g,
                fibre_g=food.fibre_g,
                sugar_g=food.sugar_g,
                sodium_mg=food.sodium_mg,
                dietary_category=food.dietary_category,
                allergens=list(food.allergens or []),
                ingredients=list(food.ingredients or []),
                score=item_row.score,
                review_status=item_row.review_status,
                explanation=item_row.explanation,
                limitations=item_row.limitations,
                data_source=item_row.data_source,
                source_reference=food.source_reference,
            )
        )

    meal_groups = [
        NutritionalMealGroupResponse(
            meal_category=cat,
            items=grouped.get(cat, []),
            empty_message=(
                f"No verified {cat} suggestion matches the patient's current filters."
                if not grouped.get(cat)
                else None
            ),
        )
        for cat in MEAL_CATEGORIES
    ]

    return NutritionalAnalysisResponse(
        analysis_id=analysis.id,
        suggestion_id=suggestion.id,
        patient_id=patient.id,
        engine_version=analysis.engine_version,
        data_completeness=analysis.data_completeness,
        missing_fields=list(analysis.missing_fields or []),
        bmi=analysis.bmi,
        excluded_categories=list(analysis.excluded_categories or []),
        overall_review_status=suggestion.overall_review_status,
        patient_summary=dict(analysis.summary or {}),
        meal_groups=meal_groups,
        created_at=analysis.created_at,
    )
