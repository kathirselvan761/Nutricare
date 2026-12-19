"""
NutriCare AI - STEP 16 Non-Communicable Disease (NCD) & Metabolic Educational Knowledge Base.

All guidance adheres strictly to candidate corpus boundaries (WHO, CDC, MedlinePlus, NHS)
plus explicit clinical-review and missing-corpus caveats (e.g., CKD / MASLD / ICMR-NIN pending).
"""

from __future__ import annotations

from chatbot.nutrition.nutrition_schemas import NcdConditionGuide


_NCD_GUIDES: dict[str, NcdConditionGuide] = {
    "type_2_diabetes": NcdConditionGuide(
        condition_id="type_2_diabetes",
        display_name="Type 2 Diabetes & Prediabetes Nutrition Education",
        verified_corpus_sources=("who_diabetes", "who_healthy_diet", "nhs_balanced_diet", "who_physical_activity"),
        corpus_governance_note="Candidate WHO/NHS research references pending clinical approval (niddk_diabetes_living excluded as REVIEW_REQUIRED).",
        core_educational_points=(
            "Keep free sugars under 10% of daily energy intake (WHO cites additional benefit below 5%).",
            "Emphasize high-fiber non-starchy vegetables, pulses/lentils, and measured whole grains over refined sweets and sugary drinks.",
            "Combine regular moderate aerobic physical activity (~150 minutes/week per WHO adult guidance) with physician monitoring.",
        ),
        helpful_dietary_patterns=("High-fiber non-starchy vegetables (keerai, gourds)", "Whole pulses (sambar, sundal)", "Measured whole millets (ragi, thinai)"),
        foods_to_limit_or_moderate=("Sugar-sweetened beverages and fruit juices", "Large servings of polished white rice or deep-fried sweets", "Trans fats and excess saturated fats"),
        warning_signs_seek_care=("Blurred vision, non-healing foot sores, severe thirst/urination, or suspected hypoglycemia symptoms require prompt medical care.",),
        missing_numeric_guidance_note="Individual carbohydrate grams and insulin/medication timing must only be set by your clinician or registered dietitian.",
    ),
    "hypertension": NcdConditionGuide(
        condition_id="hypertension",
        display_name="Hypertension (High Blood Pressure) Education",
        verified_corpus_sources=("who_hypertension", "cdc_high_blood_pressure", "who_healthy_diet"),
        corpus_governance_note="Grounded in WHO hypertension/healthy diet and CDC blood pressure candidate facts.",
        core_educational_points=(
            "Limit total salt intake to less than 5 g per day (approximately 2 g sodium/day per WHO).",
            "High blood pressure commonly causes no noticeable symptoms, making periodic clinical measurement vital.",
            "Include >= 400 g daily fruits and vegetables while limiting pickles, papads, salted snacks, and processed meats.",
        ),
        helpful_dietary_patterns=("Fresh leafy greens and vegetables", "Low-salt home-cooked sambar and rasam flavored with cumin/pepper", "Whole grains and pulses"),
        foods_to_limit_or_moderate=("Pickles, appalam/papad, salted savory snacks", "Hidden sodium in packaged sauces, noodles, and processed foods", "Excess alcohol and tobacco exposure"),
        warning_signs_seek_care=("Severe headache, chest pain, shortness of breath, vision changes, or numbness require urgent emergency care.",),
        missing_numeric_guidance_note="Exact daily sodium restriction below 2 g or fluid limits depend on heart/kidney evaluation by your doctor.",
    ),
    "high_cholesterol": NcdConditionGuide(
        condition_id="high_cholesterol",
        display_name="Dyslipidemia & High Cholesterol Education",
        verified_corpus_sources=("medlineplus_cholesterol", "who_healthy_diet", "nhs_balanced_diet"),
        corpus_governance_note="Grounded in MedlinePlus cholesterol and WHO dietary fats candidate guidance.",
        core_educational_points=(
            "Total fat should stay below 30% of daily energy; keep saturated fat under 10% and industrially produced trans fat below 1% (WHO).",
            "Excess LDL cholesterol contributes to arterial plaque buildup over time.",
            "Soluble fiber from pulses, oats, vegetables, and whole grains supports healthier lipid patterns alongside medical follow-up.",
        ),
        helpful_dietary_patterns=("Pulses, whole grams, okra/bhindi, leafy vegetables", "Small measured amounts of unsaturated cooking oils", "Steamed idli or lightly prepared home dishes"),
        foods_to_limit_or_moderate=("Deep-fried snacks, vanaspati/partially hydrogenated oils", "Full-fat ghee/butter excess and fatty meats", "Ultraprocessed bakery pastries"),
        warning_signs_seek_care=("Sudden chest pressure, jaw/left-arm discomfort, or acute shortness of breath is an emergency.",),
        missing_numeric_guidance_note="Target LDL/HDL numbers and statin therapy decisions require clinician lipid panel review.",
    ),
    "obesity": NcdConditionGuide(
        condition_id="obesity",
        display_name="Overweight & Obesity Education",
        verified_corpus_sources=("who_obesity_overweight", "cdc_healthy_eating", "who_physical_activity"),
        corpus_governance_note="Grounded in WHO obesity/physical activity and CDC healthy eating candidate facts.",
        core_educational_points=(
            "Global WHO adult cutoffs define overweight at BMI >= 25.0 kg/m^2 and obesity at BMI >= 30.0 kg/m^2 (South Asian clinical screening often considers lower thresholds with physician review).",
            "Focus on balanced nutrient-dense meals, portion awareness, reduced liquid calories, and >= 150-300 min/week moderate activity.",
        ),
        helpful_dietary_patterns=("Half-plate non-starchy vegetables", "Lean protein/lentil pairing for satiety", "Water or unsweetened buttermilk instead of sugary drinks"),
        foods_to_limit_or_moderate=("Sweetened beverages, sweets, oversized refined-grain meals", "Deep-fried energy-dense snacks"),
        warning_signs_seek_care=("Rapid unexplained weight shifts, sleep apnea symptoms, or joint pain warrant medical evaluation.",),
        missing_numeric_guidance_note="Safe daily calorie deficits must be tailored clinically, especially with comorbid conditions.",
    ),
    "masld_fatty_liver": NcdConditionGuide(
        condition_id="masld_fatty_liver",
        display_name="MASLD / NAFLD (Fatty Liver) Educational Overview",
        verified_corpus_sources=("who_healthy_diet", "who_obesity_overweight", "who_physical_activity"),
        corpus_governance_note="niddk_masld_nafld remains excluded (REVIEW_REQUIRED); general metabolic lifestyle education shown safely.",
        core_educational_points=(
            "General metabolic liver support emphasizes avoiding alcohol, limiting added sugars (especially sugary drinks/fructose), reducing saturated fat, and gradual sustainable weight & activity management.",
            "Condition-specific liver staging (fibrosis risk, enzyme tracking) requires hepatology/physician evaluation.",
        ),
        helpful_dietary_patterns=("High-fiber vegetables, dals, whole grains", "Steamed/boiled home preparations with minimal oil"),
        foods_to_limit_or_moderate=("Alcohol, sugary sodas, sweets, and fried ultra-processed foods",),
        warning_signs_seek_care=("Jaundice (yellow eyes/skin), abdominal swelling, or right-upper abdominal pain requires prompt medical attention.",),
        missing_numeric_guidance_note="Detailed liver disease staging diets require specialist guidance once clinical review approves dedicated NIDDK material.",
    ),
    "ckd": NcdConditionGuide(
        condition_id="ckd",
        display_name="Chronic Kidney Disease (CKD) Safety-First Overview",
        verified_corpus_sources=("who_hypertension", "who_diabetes"),
        corpus_governance_note="niddk_ckd_nutrition excluded (REVIEW_REQUIRED). High safety caution enforced against unverified potassium/phosphorus/protein suggestions.",
        core_educational_points=(
            "Kidney nutrition depends critically on CKD stage, lab serum potassium, phosphorus, fluid balance, and dialysis status.",
            "General safety includes avoiding unverified herbal supplements/high-salt processed foods and getting individualized renal dietitian orders.",
        ),
        helpful_dietary_patterns=("Clinician-verified low-sodium fresh home meals matching lab potassium/phosphorus targets",),
        foods_to_limit_or_moderate=("High-sodium processed foods, pickles, OTC NSAIDs/unverified herbal mixtures",),
        warning_signs_seek_care=("Reduced urination, severe swelling of legs/face, nausea, or shortness of breath requires urgent clinician evaluation.",),
        missing_numeric_guidance_note="CRITICAL: Specific protein, potassium (e.g., banana/coconut water/keerai restriction), and fluid limits CANNOT be safely estimated without kidney labs.",
    ),
    "anemia": NcdConditionGuide(
        condition_id="anemia",
        display_name="Anemia & Iron Awareness",
        verified_corpus_sources=("medlineplus_anemia", "who_healthy_diet"),
        corpus_governance_note="Grounded in MedlinePlus anemia candidate facts.",
        core_educational_points=(
            "Anemia reduces red blood cell oxygen delivery and can cause fatigue, dizziness, pale skin, or shortness of breath.",
            "Dietary iron absorption from plant foods (green leafy vegetables, lentils) is supported by Vitamin C-rich foods like amla/lemon/guava.",
        ),
        helpful_dietary_patterns=("Keerai/greens paired with lemon or vitamin-C fruits", "Lentils, roasted chana, whole grains"),
        foods_to_limit_or_moderate=("Avoid drinking tea/coffee immediately with iron-rich meals as tannins can reduce plant iron absorption",),
        warning_signs_seek_care=("Chest pain, fainting, severe breathlessness, or heavy unexplained bleeding needs urgent clinical evaluation.",),
        missing_numeric_guidance_note="Iron supplements must only be dosed after CBC/ferritin confirmation by a doctor.",
    ),
    "thyroid": NcdConditionGuide(
        condition_id="thyroid",
        display_name="Thyroid Disorders Nutrition Awareness",
        verified_corpus_sources=("medlineplus_thyroid", "medlineplus_medicines"),
        corpus_governance_note="Grounded in MedlinePlus thyroid and medicines candidate facts.",
        core_educational_points=(
            "The thyroid gland regulates metabolism; both hypothyroidism and hyperthyroidism require medical lab monitoring (TSH/hormones).",
            "Maintain consistent iodized salt (within hypertension sodium limits) and ask your doctor/pharmacist before taking high-dose calcium, iron, or soy at the exact same time as thyroid medication.",
        ),
        helpful_dietary_patterns=("Balanced whole grains, vegetables, lentils, and adequate protein", "Consistent timing between thyroid tablets and breakfast per prescription"),
        foods_to_limit_or_moderate=("Unverified high-iodine kelp supplements", "Excess ultra-processed foods"),
        warning_signs_seek_care=("Rapid heartbeat, severe fatigue, unexplained weight extremes, or neck swelling warrants physician review.",),
        missing_numeric_guidance_note="Hormone dosage adjustments depend solely on doctor-ordered thyroid blood tests.",
    ),
    "pcos": NcdConditionGuide(
        condition_id="pcos",
        display_name="Polycystic Ovary Syndrome (PCOS) Lifestyle Education",
        verified_corpus_sources=("medlineplus_pcos", "who_healthy_diet", "who_physical_activity"),
        corpus_governance_note="Grounded in MedlinePlus PCOS and WHO healthy diet/activity candidate facts.",
        core_educational_points=(
            "PCOS often involves insulin resistance and hormone imbalance alongside irregular cycles.",
            "Steady balanced meals pairing high-fiber millets/vegetables with protein plus regular physical activity help support insulin sensitivity.",
        ),
        helpful_dietary_patterns=("Millets (ragi, thinai), whole dals, sundal, leafy vegetables", "Consistent daily walking and resistance exercise"),
        foods_to_limit_or_moderate=("Refined sugary snacks, sweetened coffee/tea, sugary beverages",),
        warning_signs_seek_care=("Prolonged absent bleeding, severe pelvic pain, or new diabetes symptoms warrant OB-GYN/physician evaluation.",),
        missing_numeric_guidance_note="Medication or hormonal treatments must be discussed with your clinician.",
    ),
    "food_allergies": NcdConditionGuide(
        condition_id="food_allergies",
        display_name="Food Allergies & Label Safety",
        verified_corpus_sources=("medlineplus_food_allergy",),
        corpus_governance_note="Grounded in MedlinePlus food allergy candidate facts.",
        core_educational_points=(
            "Food allergy is an immune-system reaction that can become rapidly dangerous even from trace allergen exposure (distinct from digestive intolerance).",
            "Strictly avoid known trigger allergens such as peanuts, tree nuts, shellfish, milk, egg, soy, sesame, or wheat, and verify hidden chutney/gravy thickeners.",
        ),
        helpful_dietary_patterns=("Safe non-cross-contaminated home preparation", "Reading ingredient labels on every packaged snack"),
        foods_to_limit_or_moderate=("Exact confirmed allergens (e.g., peanuts in Tamil Nadu coconut chutney or podi mixes)",),
        warning_signs_seek_care=("Throat tightness, wheezing, facial/lip swelling, or dizziness (anaphylaxis) is a life-threatening emergency.",),
        missing_numeric_guidance_note="Allergy testing and epinephrine auto-injector prescriptions belong strictly to your allergist/doctor.",
    ),
    "lactose_intolerance": NcdConditionGuide(
        condition_id="lactose_intolerance",
        display_name="Lactose Intolerance Digestive Guidance",
        verified_corpus_sources=("medlineplus_lactose_intolerance", "medlineplus_food_allergy", "medlineplus_digestive"),
        corpus_governance_note="Grounded in MedlinePlus lactose intolerance & digestive candidate facts.",
        core_educational_points=(
            "Lactose intolerance stems from reduced lactase enzyme breaking down milk sugar, causing bloating, gas, or loose stools (not an immune milk allergy).",
            "Calcium and protein needs can still be met through fortified non-dairy options, ragi, greens, sesame, or doctor/tolerated small fermented portions if appropriate.",
        ),
        helpful_dietary_patterns=("Ragi, drumstick leaves, sesame (if non-allergic), fortified soy/plant milks",),
        foods_to_limit_or_moderate=("Plain cow/buffalo milk, cream gravies, milk-based sweets",),
        warning_signs_seek_care=("Hives, wheezing, blood in stool, or weight loss requires medical differentiation from true allergy or celiac/IBD.",),
        missing_numeric_guidance_note="Specific calcium supplement dosage should be discussed with a clinician.",
    ),
}

_ALIASES: dict[str, str] = {
    "diabetes": "type_2_diabetes",
    "prediabetes": "type_2_diabetes",
    "type_2_diabetes": "type_2_diabetes",
    "hypertension": "hypertension",
    "high_blood_pressure": "hypertension",
    "high_cholesterol": "high_cholesterol",
    "dyslipidemia": "high_cholesterol",
    "obesity": "obesity",
    "overweight": "obesity",
    "masld": "masld_fatty_liver",
    "nafld": "masld_fatty_liver",
    "masld_fatty_liver": "masld_fatty_liver",
    "ckd": "ckd",
    "chronic_kidney_disease": "ckd",
    "anemia": "anemia",
    "thyroid": "thyroid",
    "hypothyroid": "thyroid",
    "thyroid_disorders": "thyroid",
    "pcos": "pcos",
    "ibs": "lactose_intolerance",
    "food_allergies": "food_allergies",
    "lactose_intolerance": "lactose_intolerance",
}


class NcdKnowledgeBase:
    """Safe offline registry of NCD educational guides & BMI explanation helpers."""

    @staticmethod
    def list_supported_conditions() -> tuple[str, ...]:
        return tuple(sorted(_NCD_GUIDES.keys()))

    @staticmethod
    def get_guide(condition_name: str) -> NcdConditionGuide | None:
        key = _ALIASES.get(condition_name.strip().casefold().replace(" ", "_"))
        if key is None:
            key = _ALIASES.get(condition_name.strip().casefold())
        return _NCD_GUIDES.get(key) if key else None

    @staticmethod
    def interpret_bmi(weight_kg: float, height_cm: float) -> tuple[float, str, str]:
        """Compute BMI and pair WHO global cutoff with educational Asian clinical-awareness note."""
        h_m = height_cm / 100.0
        bmi = round(weight_kg / (h_m * h_m), 2)
        if bmi < 18.5:
            cat = "Underweight (< 18.5 kg/m^2, WHO Global)"
        elif bmi < 25.0:
            cat = "Normal range (18.5-24.9 kg/m^2, WHO Global)"
        elif bmi < 30.0:
            cat = "Overweight (25.0-29.9 kg/m^2, WHO Global)"
        else:
            cat = "Obesity (>= 30.0 kg/m^2, WHO Global)"

        asian_note = (
            "Educational note: Many South Asian clinical guidelines review cardio-metabolic risk "
            "at lower BMI cutoffs (>= 23.0 overweight, >= 25.0 obesity). Discuss waist circumference "
            "and personal targets with your clinician."
        )
        return bmi, cat, asian_note
