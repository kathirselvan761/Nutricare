"""
NutriCare AI - STEP 17 Indian, Tamil Nadu & Seasonal Nutrition Educational Catalog.

All food descriptions clearly carry `PROVISIONAL_EDUCATIONAL_REFERENCE_PENDING_IFCT`
so zero fabricated gram/micronutrient numbers are invented prior to ICMR-NIN approval.
"""

from __future__ import annotations

from chatbot.nutrition.nutrition_schemas import (
    FoodConflictCheckResult,
    IndianFoodItem,
    SeasonalNutritionGuide,
)


_FOOD_CATALOG: tuple[IndianFoodItem, ...] = (
    IndianFoodItem(
        food_id="tn_idli_sambar",
        english_name="Steamed Rice-Lentil Idli with Vegetable Sambar",
        tamil_name="இட்லி மற்றும் காய்கறி சாம்பார்",
        tanglish_name="Idli with vegetable sambar",
        region_focus="tamil_nadu",
        meal_slots=("breakfast", "dinner"),
        diet_types=("vegetarian", "vegan", "eggetarian", "non_vegetarian"),
        seasons=("summer", "monsoon", "winter", "all_season"),
        qualitative_profile=("Steamed fermentation", "Paired pulse-grain amino profile", "Low added oil"),
        healthy_preparation_note="Keep sambar lightly salted with plentiful drumstick/bottle gourd and limit thick coconut-peanut chutneys.",
        healthy_alternatives=("Millet idli (ragi/kambu idli)", "Mint-coriander chutney without roasted peanuts"),
        suitable_conditions=("general_nutrition", "high_cholesterol", "masld_fatty_liver", "hypertension"),
        caution_conditions=("ckd",),
        allergen_tags=(),
    ),
    IndianFoodItem(
        food_id="tn_ragi_dosai",
        english_name="Finger Millet (Ragi) Crispy Dosai",
        tamil_name="கேழ்வரகு தோசை",
        tanglish_name="Ragi dosai",
        region_focus="tamil_nadu",
        meal_slots=("breakfast", "dinner"),
        diet_types=("vegetarian", "vegan", "eggetarian", "non_vegetarian"),
        seasons=("monsoon", "winter", "all_season"),
        qualitative_profile=("Whole millet fiber", "Plant calcium awareness", "Moderate carbohydrate swap"),
        healthy_preparation_note="Use minimal oil on tawa and pair with plain vegetable sambar rather than sugary or salty pickles.",
        healthy_alternatives=("Pesarattu green gram dosai", "Oats-vegetable adai"),
        suitable_conditions=("type_2_diabetes", "pcos", "obesity", "high_cholesterol", "lactose_intolerance"),
        caution_conditions=("ckd",),
        allergen_tags=(),
    ),
    IndianFoodItem(
        food_id="tn_kambu_koozh",
        english_name="Pearl Millet Porridge (Kambu Koozh) without Curd or with Tolerated Curd",
        tamil_name="கம்பு கூழ்",
        tanglish_name="Kambu koozh",
        region_focus="tamil_nadu",
        meal_slots=("mid_morning", "lunch"),
        diet_types=("vegetarian", "vegan", "eggetarian", "non_vegetarian"),
        seasons=("summer",),
        qualitative_profile=("Cooling summer millet", "Complex fiber", "Hydrating traditional meal"),
        healthy_preparation_note="Prepare hygienically at home, keep salt minimal, and skip dairy curd mix if lactose-intolerant or milk-allergic.",
        healthy_alternatives=("Plain ragi malt in water", "Tender vegetable soup"),
        suitable_conditions=("type_2_diabetes", "hypertension", "obesity", "summer_hydration"),
        caution_conditions=("ckd",),
        allergen_tags=("optional_dairy",),
    ),
    IndianFoodItem(
        food_id="tn_thinai_pongal",
        english_name="Foxtail Millet Pongal (Light Moong Dal & Pepper-Cumin)",
        tamil_name="தினை வெண் பொங்கல்",
        tanglish_name="Thinai pongal (low oil/ghee)",
        region_focus="tamil_nadu",
        meal_slots=("breakfast", "lunch"),
        diet_types=("vegetarian", "vegan", "eggetarian", "non_vegetarian"),
        seasons=("monsoon", "winter", "all_season"),
        qualitative_profile=("Lower glycemic load swap over white rice pongal", "Lentil protein blend"),
        healthy_preparation_note="Replace heavy ghee tempering with light sesame/groundnut-free oil tempering and extra whole peppercorns/jeera.",
        healthy_alternatives=("Varagu (kodo millet) vegetable khichdi", "Samai upma with peas"),
        suitable_conditions=("type_2_diabetes", "pcos", "obesity"),
        caution_conditions=("ckd",),
        allergen_tags=(),
    ),
    IndianFoodItem(
        food_id="tn_parboiled_rice_sambar_keerai",
        english_name="Measured Hand-Pounded/Parboiled Rice with Murungai Keerai & Dal Sambar",
        tamil_name="கைக்குத்தல் அரிசி, முருங்கைக் கீரை மற்றும் சாம்பார்",
        tanglish_name="Measured rice + murungai keerai + sambar",
        region_focus="tamil_nadu",
        meal_slots=("lunch",),
        diet_types=("vegetarian", "vegan", "eggetarian", "non_vegetarian"),
        seasons=("summer", "monsoon", "winter", "all_season"),
        qualitative_profile=("Balanced South Indian thali plate", "Leafy iron/folate source", "Measured grain portion"),
        healthy_preparation_note="Fill half the plate with keerai poriyal and vegetable kootu, one-quarter sambar/rasam, and limit rice to one measured quarter.",
        healthy_alternatives=("Broken wheat/millet rice substitute", "Brown basmati with dal palak"),
        suitable_conditions=("type_2_diabetes", "hypertension", "anemia", "high_cholesterol", "pcos"),
        caution_conditions=("ckd",),
        allergen_tags=(),
    ),
    IndianFoodItem(
        food_id="tn_sundal_pottukadalai",
        english_name="Boiled Chickpea or Green Gram Sundal (Peanut-Free)",
        tamil_name="கொண்டைக்கடலை / பாசிப்பயறு சுண்டல்",
        tanglish_name="Kondakadalai / Pasi payaru sundal",
        region_focus="tamil_nadu",
        meal_slots=("evening_snack",),
        diet_types=("vegetarian", "vegan", "eggetarian", "non_vegetarian"),
        seasons=("summer", "monsoon", "winter", "all_season"),
        qualitative_profile=("Plant protein & soluble fiber", "Zero deep-frying", "Peanut-free nut substitute"),
        healthy_preparation_note="Steamed/boiled with mustard seeds, curry leaves, grated fresh coconut moderation, and light salt; strictly exclude peanut garnish.",
        healthy_alternatives=("Roasted Bengal gram (pottukadalai) snack", "Sprouted moong salad with lemon"),
        suitable_conditions=("type_2_diabetes", "high_cholesterol", "pcos", "obesity", "hypertension"),
        caution_conditions=("ckd",),
        allergen_tags=(),
    ),
    IndianFoodItem(
        food_id="tn_buttermilk_mor",
        english_name="Spiced Thin Buttermilk (Neer Mor with Ginger & Curry Leaves)",
        tamil_name="நீர் மோர்",
        tanglish_name="Neer mor (spiced buttermilk)",
        region_focus="tamil_nadu",
        meal_slots=("mid_morning",),
        diet_types=("vegetarian", "eggetarian", "non_vegetarian"),
        seasons=("summer",),
        qualitative_profile=("Cooling hydration", "Low calorie", "Dairy fermented"),
        healthy_preparation_note="Dilute plain curd with water, crushed ginger, curry leaves, and SKIP added salt for hypertension.",
        healthy_alternatives=("Tender coconut water (elaneer) [caution CKD]", "Lemon-mint infused plain water"),
        suitable_conditions=("obesity", "hypertension", "type_2_diabetes"),
        caution_conditions=("lactose_intolerance", "milk_allergy", "ckd"),
        allergen_tags=("dairy", "lactose"),
    ),
    IndianFoodItem(
        food_id="tn_guava_amla_lemon_snack",
        english_name="Fresh Guava (Koyya) Slices or Warm Vegetable Rasam Soup",
        tamil_name="கொய்யாப் பழம் / ரசம்",
        tanglish_name="Guava slices / Lemon water",
        region_focus="south_indian",
        meal_slots=("mid_morning", "evening_snack"),
        diet_types=("vegetarian", "vegan", "eggetarian", "non_vegetarian"),
        seasons=("summer", "monsoon", "winter", "all_season"),
        qualitative_profile=("Vitamin C & fruit fiber", "Naturally dairy-free & gluten-free & nut-free"),
        healthy_preparation_note="Wash fruits thoroughly in clean drinking water, eat whole without added chat-masala salt.",
        healthy_alternatives=("Papaya cubes", "Crisp cucumber sticks with lemon"),
        suitable_conditions=("type_2_diabetes", "hypertension", "anemia", "lactose_intolerance", "food_allergies", "high_cholesterol"),
        caution_conditions=("ckd",),
        allergen_tags=(),
    ),
    IndianFoodItem(
        food_id="in_chapati_vegetable_dal",
        english_name="Whole Wheat Chapati with Vegetable Dal Curry",
        tamil_name="கோதுமை சப்பாத்தி மற்றும் காய்கறி கூட்டு",
        tanglish_name="Wheat chapati + veg dal",
        region_focus="pan_indian",
        meal_slots=("dinner", "lunch"),
        diet_types=("vegetarian", "vegan", "eggetarian", "non_vegetarian"),
        seasons=("monsoon", "winter", "all_season"),
        qualitative_profile=("Whole grain wheat fiber", "Measured roti portions"),
        healthy_preparation_note="Prepare dry phulka/chapati without heavy butter or oil; pair with low-salt palak/lauki dal.",
        healthy_alternatives=("Jowar/ragi millet roti (gluten-free)", "Thinai dosa with sambar"),
        suitable_conditions=("type_2_diabetes", "hypertension", "high_cholesterol", "obesity"),
        caution_conditions=("gluten_intolerance", "ckd"),
        allergen_tags=("gluten", "wheat"),
    ),
    IndianFoodItem(
        food_id="tn_millet_veg_upma_dinner",
        english_name="Kodo/Little Millet Vegetable Upma (Gluten-Free & Nut-Free)",
        tamil_name="வரகு / சாமை காய்கறி உப்புமா",
        tanglish_name="Varagu / Samai veg upma",
        region_focus="tamil_nadu",
        meal_slots=("dinner", "breakfast"),
        diet_types=("vegetarian", "vegan", "eggetarian", "non_vegetarian"),
        seasons=("summer", "monsoon", "winter", "all_season"),
        qualitative_profile=("Gluten-free, dairy-free, peanut-free", "High vegetable ratio"),
        healthy_preparation_note="Skip cashews/peanuts in tempering; load generously with beans, carrots, peas, and curry leaves.",
        healthy_alternatives=("Steamed vegetable idiyappam (red rice)", "Ragi dosai with sambar"),
        suitable_conditions=("type_2_diabetes", "hypertension", "food_allergies", "lactose_intolerance", "gluten_intolerance", "pcos"),
        caution_conditions=("ckd",),
        allergen_tags=(),
    ),
)

_SEASONAL_GUIDES: dict[str, SeasonalNutritionGuide] = {
    "summer": SeasonalNutritionGuide(
        season="summer",
        hydration_focus="Prioritize safe plain water, unsweetened buttermilk (if dairy-tolerated), lemon water, and watery gourds rather than bottled sodas.",
        food_safety_notes=(
            "Cooked rice, coconut chutneys, and sambar spoil quickly in Tamil Nadu summer heat — consume fresh or refrigerate promptly.",
            "Avoid street-side pre-cut unwashed fruit and doubtful ice blocks.",
        ),
        encouraged_regional_foods=("Ash gourd (poosanikai), bottle gourd (surakkai), snake gourd (pudalangai)", "Cucumber, freshly washed watermelon/guava portions", "Kambu/ragi morning meals when prepared hygienically"),
        caution_foods=("Deep-fried spicy vadas and bajjis causing thirst/reflux", "Excess tea/coffee and sugary cold drinks", "Note: CKD patients must check fluid/potassium limits before tender coconut water"),
        disclaimer="Educational seasonal guidance only (clinical_use_allowed=False).",
    ),
    "monsoon": SeasonalNutritionGuide(
        season="monsoon",
        hydration_focus="Drink boiled/filtered water and warm spiced broths (milagu/jeera rasam) while keeping salt moderate.",
        food_safety_notes=(
            "Monsoon humidity increases water-borne and leafy-green contamination risks — wash keerai thoroughly in clean water and cook completely.",
            "Store grains, spices, and pulses in dry airtight containers to prevent fungal growth.",
        ),
        encouraged_regional_foods=("Freshly cooked vegetable rasam and steamed idli", "Warm moong dal soups, steamed thinai pongal", "Vitamin C fruits (amla, guava) washed cleanly"),
        caution_foods=("Raw unwashed street salads, uncovered chutneys", "Heavy oily street snacks"),
        disclaimer="Educational seasonal guidance only (clinical_use_allowed=False).",
    ),
    "winter": SeasonalNutritionGuide(
        season="winter",
        hydration_focus="Maintain intentional hydration with lukewarm water even when thirst cues drop in cooler months.",
        food_safety_notes=("Pair warming mild spices like pepper, ginger, and jeera in moderate low-sodium home cooking.",),
        encouraged_regional_foods=("Fresh winter vegetables (carrots, greens, gourds), whole dals", "Steamed millet adai or thinai dishes", "Amla (nellikai), citrus fruits, moderate roasted seeds/nuts if non-allergic"),
        caution_foods=("Excess refined jaggery/sugar winter sweets", "Sedentary winter overeating without physical activity"),
        disclaimer="Educational seasonal guidance only (clinical_use_allowed=False).",
    ),
}


def get_seasonal_guidance(season: str) -> SeasonalNutritionGuide:
    key = season.strip().casefold()
    if key not in _SEASONAL_GUIDES:
        key = "summer"
    return _SEASONAL_GUIDES[key]


class IndianFoodCatalog:
    """Offline educational catalog for South Indian & Tamil Nadu healthy meals and safe swaps."""

    @staticmethod
    def list_all() -> tuple[IndianFoodItem, ...]:
        return _FOOD_CATALOG

    @staticmethod
    def check_conflicts(
        food: IndianFoodItem,
        *,
        allergies: tuple[str, ...] = (),
        conditions: tuple[str, ...] = (),
        dietary_restrictions: tuple[str, ...] = (),
        diet_preference: str = "vegetarian",
    ) -> FoodConflictCheckResult:
        all_allergens = {a.strip().casefold() for a in allergies} | {r.strip().casefold() for r in dietary_restrictions}
        norm_conds = {c.strip().casefold() for c in conditions}

        conflicts: list[str] = []
        if food.allergen_status == "NOT_ESTABLISHED":
            conflicts.append("Unknown allergen status is blocked rather than assumed safe (consistent with safety_filter).")
        if diet_preference == "vegan" and any(t in food.allergen_tags for t in ("dairy", "egg", "fish")):
            conflicts.append("Contains animal/dairy component incompatible with vegan diet.")
        if any(a in all_allergens for a in ("milk", "dairy", "lactose", "lactose_intolerance", "dairy_free")) and (
            "dairy" in food.allergen_tags or "lactose" in food.allergen_tags or "lactose_intolerance" in food.caution_conditions
        ):
            conflicts.append("Dairy/lactose component conflicts with lactose intolerance / dairy restriction.")
        if any(a in all_allergens for a in ("gluten", "wheat", "celiac", "gluten_intolerance", "gluten_free")) and (
            "gluten" in food.allergen_tags or "wheat" in food.allergen_tags
        ):
            conflicts.append("Contains wheat/gluten.")
        if any("peanut" in a for a in all_allergens) and "peanuts" in food.allergen_tags:
            conflicts.append("Peanut allergen conflict.")

        cautions: list[str] = []
        for cond in norm_conds:
            for cc in food.caution_conditions:
                if cc in cond or cond in cc:
                    cautions.append(f"Condition caution ({cond}): consult physician/dietitian for individual targets.")

        return FoodConflictCheckResult(
            food_id=food.food_id,
            food_name=food.english_name,
            is_safe_candidate=(len(conflicts) == 0),
            allergen_conflicts=tuple(conflicts),
            condition_cautions=tuple(cautions),
            suggested_safe_swaps=food.healthy_alternatives,
        )

    @staticmethod
    def filter_foods(
        *,
        slot: str | None = None,
        diet_preference: str = "vegetarian",
        allergies: tuple[str, ...] = (),
        conditions: tuple[str, ...] = (),
        dietary_restrictions: tuple[str, ...] = (),
        season: str | None = None,
    ) -> list[IndianFoodItem]:
        results: list[IndianFoodItem] = []
        for item in _FOOD_CATALOG:
            if diet_preference not in item.diet_types:
                continue
            if slot is not None and slot not in item.meal_slots:
                continue
            if season is not None and ("all_season" not in item.seasons and season not in item.seasons):
                continue
            chk = IndianFoodCatalog.check_conflicts(
                item,
                allergies=allergies,
                conditions=conditions,
                dietary_restrictions=dietary_restrictions,
                diet_preference=diet_preference,
            )
            if chk.is_safe_candidate:
                results.append(item)
        return results
