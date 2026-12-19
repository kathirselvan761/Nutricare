"""
NutriCare AI - STEP 15 Personalized Nutrition Education Engine.
"""

from __future__ import annotations

from chatbot.multilingual.response_policy import MultilingualResponsePolicy
from chatbot.nutrition.indian_food_kb import IndianFoodCatalog, get_seasonal_guidance
from chatbot.nutrition.ncd_knowledge import NcdKnowledgeBase
from chatbot.nutrition.nutrition_schemas import NcdConditionGuide, PersonalizedNutritionBrief
from chatbot.patient_context import PatientProfile


class PersonalizationEngine:
    """Generates safe educational personalization from synthetic or explicit profiles."""

    @staticmethod
    def build_brief(
        profile: PatientProfile,
        *,
        profile_source: str = "synthetic_test_profile",
    ) -> PersonalizedNutritionBrief:
        bmi, cat, asian_note = NcdKnowledgeBase.interpret_bmi(profile.weight_kg, profile.height_cm)
        lang = MultilingualResponsePolicy.resolve_language("", profile.language)
        framing = MultilingualResponsePolicy.get_framing(lang)

        guides: list[NcdConditionGuide] = []
        for cond in profile.diagnosed_conditions:
            g = NcdKnowledgeBase.get_guide(cond)
            if g is not None:
                guides.append(g)

        points: list[str] = [
            f"Calculated BMI: {bmi} kg/m^2 — {cat}.",
            asian_note,
            f"Strictly exclude recorded allergens: {', '.join(profile.food_allergies) if profile.food_allergies else 'none specified'}.",
            f"Respect dietary preference ({profile.food_preference}) and restrictions ({', '.join(profile.dietary_restrictions) if profile.dietary_restrictions else 'none'}).",
        ]
        for g in guides:
            points.append(f"{g.display_name}: {g.core_educational_points[0]}")

        safe_foods = IndianFoodCatalog.filter_foods(
            diet_preference=profile.food_preference,
            allergies=tuple(profile.food_allergies),
            conditions=tuple(profile.diagnosed_conditions),
            dietary_restrictions=tuple(profile.dietary_restrictions),
            season=profile.season,
        )

        return PersonalizedNutritionBrief(
            bmi_value=bmi,
            bmi_category_who_global=cat,
            bmi_asian_cutoff_note=asian_note,
            active_conditions=tuple(profile.diagnosed_conditions),
            active_allergies=tuple(profile.food_allergies),
            dietary_restrictions=tuple(profile.dietary_restrictions),
            season=profile.season,
            language=lang,
            prioritized_educational_points=tuple(points),
            condition_guides=tuple(guides),
            recommended_indian_foods=tuple(safe_foods[:6]),
            seasonal_guide=get_seasonal_guidance(profile.season),
            profile_source=(
                "user_provided_anonymous_preferences"
                if profile_source == "user_provided_anonymous_preferences"
                else "synthetic_test_profile"
            ),
            clinical_use_allowed=False,
            disclaimer=framing.educational_disclaimer,
        )
