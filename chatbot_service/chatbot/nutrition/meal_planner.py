"""
NutriCare AI - STEP 18 Educational Daily Meal Suggestion Planner.

Constructs allergy-safe, restriction-compliant, culturally authentic Tamil Nadu / Indian
daily meal suggestions strictly without fabricating numeric calorie/nutrient values.
"""

from __future__ import annotations

from chatbot.multilingual.response_policy import MultilingualResponsePolicy
from chatbot.nutrition.indian_food_kb import IndianFoodCatalog, get_seasonal_guidance
from chatbot.nutrition.nutrition_schemas import (
    DailyMealPlanRequest,
    DailyMealPlanResponse,
    MealSlotName,
    PlannedMealSlot,
)


_MEAL_SLOTS: tuple[MealSlotName, ...] = (
    "breakfast",
    "mid_morning",
    "lunch",
    "evening_snack",
    "dinner",
)


class DailyMealPlanner:
    """Deterministic fail-safe daily South Indian educational meal planner."""

    @staticmethod
    def build_plan(request: DailyMealPlanRequest) -> DailyMealPlanResponse:
        seasonal = get_seasonal_guidance(request.season)
        framing = MultilingualResponsePolicy.get_framing(request.language)

        used_food_ids: set[str] = set()
        planned_slots: list[PlannedMealSlot] = []
        warnings: list[str] = []

        norm_conds = {c.strip().casefold() for c in request.conditions}
        if any("ckd" in c or "kidney" in c for c in norm_conds) and not request.ckd_stage_or_labs_provided:
            warnings.append(
                "CKD SAFETY NOTICE: Chronic kidney disease diets require individualized clinical potassium, phosphorus, protein, and fluid limits based on your lab reports."
            )
        if request.current_medications:
            warnings.append(
                "MEDICATION REVIEW REQUIRED: Active medications detected; clinician or pharmacist review is required before changing diet around prescriptions."
            )

        for slot in _MEAL_SLOTS:
            candidates = IndianFoodCatalog.filter_foods(
                slot=slot,
                diet_preference=request.diet_preference,
                allergies=request.allergies,
                conditions=request.conditions,
                dietary_restrictions=request.dietary_restrictions,
                season=request.season,
            )
            if not candidates:
                # Relax seasonal filter while strictly maintaining allergy, restriction, and diet safety
                candidates = IndianFoodCatalog.filter_foods(
                    slot=slot,
                    diet_preference=request.diet_preference,
                    allergies=request.allergies,
                    conditions=request.conditions,
                    dietary_restrictions=request.dietary_restrictions,
                    season=None,
                )

            if not candidates:
                warnings.append(
                    f"No pre-verified allergen-free candidate found for slot '{slot}'; please consult a clinical dietitian."
                )
                continue

            # Prefer non-repeated item and items matching active conditions
            candidates.sort(
                key=lambda f: (
                    f.food_id in used_food_ids,
                    -len(set(f.suitable_conditions) & norm_conds),
                    f.food_id,
                )
            )
            chosen = candidates[0]
            used_food_ids.add(chosen.food_id)

            tip = chosen.healthy_preparation_note
            if request.allergies:
                tip += f" Strictly verify zero {', '.join(request.allergies)} cross-contact."
            if any("sodium" in r.casefold() or "salt" in r.casefold() for r in request.dietary_restrictions) or "hypertension" in norm_conds:
                tip += " Keep total added daily salt < 5 g (WHO guideline)."

            planned_slots.append(
                PlannedMealSlot(
                    slot=slot,
                    suggested_food=chosen,
                    portion_and_preparation_tip=tip,
                    safe_alternatives=chosen.healthy_alternatives,
                )
            )

        return DailyMealPlanResponse(
            success=True,
            diet_preference=request.diet_preference,
            season=request.season,
            language=request.language,
            allergens_excluded=request.allergies,
            conditions_considered=request.conditions,
            meal_slots=tuple(planned_slots),
            hydration_note=seasonal.hydration_focus,
            seasonal_guidance=seasonal,
            warnings=tuple(dict.fromkeys(warnings)),
            profile_source=request.profile_source,
            data_provenance_notice=(
                "Food suggestions use qualitative educational Tamil Nadu/Indian nutrition references "
                "(PROVISIONAL_EDUCATIONAL_REFERENCE_PENDING_IFCT); exact nutrient tables require ICMR-NIN approval."
            ),
            clinical_use_allowed=False,
            patient_facing_allowed=False,
            disclaimer=framing.educational_disclaimer,
        )
