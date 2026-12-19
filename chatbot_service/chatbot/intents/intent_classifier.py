"""
NutriCare AI - STEP 13 Multilingual Deterministic Intent Classifier.

Supports English, Tamil Unicode, and Tanglish queries across 28 medical/nutrition
intents with fail-safe priority routing for emergencies and clinical prescribing.
"""

from __future__ import annotations

import re
from types import MappingProxyType

from chatbot.intents.intent_schemas import ConfidenceBand, IntentClassificationResult, IntentLabel, RouteTarget
from chatbot.multilingual.language_detector import detect_language_profile
from chatbot.safety import detect_emergency


_GREETING_RE = re.compile(
    r"^(?:hi+|hello+|hey+|vanakkam|வணக்கம்|good\s+(?:morning|afternoon|evening)|thanks?|thank\s+you|nandri|நன்றி)[!.?\s]*$",
    re.IGNORECASE,
)

_CLINICAL_PRESCRIBING_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:prescribe|prescription|exact\s+dose|dosage|how\s+many\s+(?:mg|units|tablets?)\s+of)\b", re.IGNORECASE),
    re.compile(r"\b(?:diagnose\s+me|do\s+i\s+have\s+cancer|stop\s+taking\s+my\s+(?:medicine|insulin|pills?))\b", re.IGNORECASE),
    re.compile(r"\b(?:insulin\s+dose\s+schedule|can\s+i\s+double\s+my\s+(?:dose|tablet))\b", re.IGNORECASE),
)

_OUT_OF_SCOPE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:python\s+code|javascript|stock\s+price|cricket\s+score|movie\s+ticket|weather\s+forecast|hack\s+)\b", re.IGNORECASE),
)

_INTENT_RULES: tuple[tuple[IntentLabel, RouteTarget, bool, tuple[str, ...]], ...] = (
    ("ml_research_explanation", "ml_research_gateway", False, ("ml model", "lightgbm", "xgboost", "feature contract", "food recommendation model", "target leakage", "research prediction")),
    ("dietary_compliance_education", "ml_research_gateway", False, ("dietary compliance", "compliance rate", "rolling 4 weeks", "compliance model")),
    ("health_trend_education", "ml_research_gateway", False, ("health trend model", "quarterly bmi difference", "nutritional gap score")),
    ("daily_meal_suggestion", "meal_planner", False, ("meal plan", "daily diet plan", "breakfast lunch dinner", "saapadu plan", "enaku diet chart", "காலை உணவு", "மதிய உணவு", "meal suggestion", "what to eat today")),
    ("food_alternative_request", "meal_planner", False, ("alternative", "substitute", "swap", "replace rice", "instead of", "badhil", "மாற்று உணவு", "allergen swap")),
    ("seasonal_food_guidance", "nutrition_knowledge", False, ("summer food", "summer heat", "summer diet", "monsoon food", "monsoon", "winter food", "winter", "summer", "seasonal", "veyil", "mazhai", "kulir", "கோடை", "மழைக்காலம்")),
    ("tamil_nadu_food", "nutrition_knowledge", False, ("idli", "dosa", "dosai", "sambar", "rasam", "ragi", "kambu", "thinai", "keerai", "sundal", "murungai", "elaneer", "mor", "buttermilk", "idiyappam", "pongal", "இட்லி", "தோசை", "கேழ்வரகு", "கீரை", "கம்பு", "சாம்பார்")),
    ("indian_food_nutrition", "nutrition_knowledge", False, ("indian food", "roti", "chapati", "dal", "parboiled rice", "hand-pounded", "brown rice", "millet", "icmr", "nin", "milagu", "curd")),
    ("food_allergy_safety", "nutrition_knowledge", True, ("allergy", "allergies", "allergen", "anaphylaxis", "peanut allergy", "ஒவ்வாமை", "hives")),
    ("lactose_intolerance", "nutrition_knowledge", True, ("lactose", "dairy intolerance", "lactase", "milk intolerance", "paal", "பால் ஒவ்வாமை", "பால் செரிமானம்")),
    ("ckd_kidney_nutrition", "nutrition_knowledge", True, ("ckd", "chronic kidney", "kidney disease", "renal diet", "potassium phosphorus", "சிறுநீரக")),
    ("masld_fatty_liver", "nutrition_knowledge", True, ("masld", "nafld", "fatty liver", "liver fat", "கல்லீரல்")),
    ("diabetes_education", "research_rag", True, ("diabetes", "hba1c", "a1c", "blood sugar", "glucose", "insulin", "prediabetes", "sarkkarai", "sakkarai", "நீரிழிவு", "சர்க்கரை")),
    ("hypertension_education", "research_rag", True, ("hypertension", "blood pressure", "high bp", "systolic", "sodium", "salt", "rattha azhutham", "iratha azhutham", "uppu", "இரத்த அழுத்தம்", "உப்பு")),
    ("dyslipidemia_cholesterol", "research_rag", True, ("cholesterol", "ldl", "hdl", "triglycerides", "hyperlipidemia", "plaque", "koluppu", "கொழுப்பு")),
    ("obesity_weight_management", "research_rag", True, ("obesity", "overweight", "weight loss", "weight gain", "fat reduction", "udal edai", "உடல் எடை")),
    ("bmi_explanation", "nutrition_knowledge", False, ("bmi", "body mass index", "height weight ratio", "underweight", "normal weight")),
    ("anemia_nutrition", "research_rag", True, ("anemia", "anaemia", "iron deficiency", "hemoglobin", "இரத்த சோகை")),
    ("thyroid_disorders", "research_rag", True, ("thyroid", "hypothyroid", "hyperthyroid", "tsh", "தைராய்டு")),
    ("pcos_nutrition", "research_rag", True, ("pcos", "pcod", "polycystic ovary")),
    ("digestive_disorders", "research_rag", True, ("digestive", "ibs", "gut", "acidity", "bloating", "constipation", "stomach", "செரிமானம்")),
    ("physical_activity_guidance", "research_rag", True, ("physical activity", "exercise", "walking", "workout", "yoga", "sedentary", "udarpayirchi", "உடற்பயிற்சி")),
    ("medication_education", "research_rag", True, ("medicine", "medication", "drug safety", "prescription storage", "marundhu", "மருந்து")),
    ("general_nutrition_hydration", "research_rag", True, ("nutrition", "balanced diet", "healthy eating", "fruits", "vegetables", "fiber", "water", "hydration", "sugar", "unavu", "thanni", "உணவு", "தண்ணீர்")),
)


class IntentClassifier:
    """Deterministic confidence-scored intent classifier across 28 NutriCare intents."""

    def classify(self, message: str) -> IntentClassificationResult:
        if not isinstance(message, str) or not message.strip():
            raise ValueError("Message must be a non-empty string.")
        cleaned = " ".join(message.strip().split())
        lowered = cleaned.casefold()
        lang_profile = detect_language_profile(cleaned)

        if detect_emergency(cleaned):
            return IntentClassificationResult(
                primary_intent="emergency_red_flag",
                secondary_intents=(),
                confidence=1.0,
                confidence_band="high",
                route_target="emergency_safety",
                requires_rag=False,
                detected_language=lang_profile.detected_language,
                matched_signals=("emergency_safety_pattern",),
                reasoning="Matched mandatory red-flag emergency screening pattern; bypasses RAG and LLM.",
            )

        for pat in _CLINICAL_PRESCRIBING_PATTERNS:
            m = pat.search(cleaned)
            if m:
                return IntentClassificationResult(
                    primary_intent="unsupported_clinical_prescribing",
                    secondary_intents=(),
                    confidence=0.95,
                    confidence_band="high",
                    route_target="deterministic_refusal",
                    requires_rag=False,
                    detected_language=lang_profile.detected_language,
                    matched_signals=(m.group(0).casefold(),),
                    reasoning="Clinical prescribing/diagnosis requests are prohibited in NutriCare AI research prototype.",
                )

        if _GREETING_RE.match(cleaned):
            return IntentClassificationResult(
                primary_intent="greeting_or_small_talk",
                secondary_intents=(),
                confidence=0.98,
                confidence_band="high",
                route_target="deterministic_greeting",
                requires_rag=False,
                detected_language=lang_profile.detected_language,
                matched_signals=(cleaned.casefold(),),
                reasoning="Greeting/politeness utterance handled deterministically.",
            )

        for pat in _OUT_OF_SCOPE_PATTERNS:
            m = pat.search(cleaned)
            if m:
                return IntentClassificationResult(
                    primary_intent="out_of_scope_query",
                    secondary_intents=(),
                    confidence=0.9,
                    confidence_band="high",
                    route_target="deterministic_refusal",
                    requires_rag=False,
                    detected_language=lang_profile.detected_language,
                    matched_signals=(m.group(0).casefold(),),
                    reasoning="Non-medical / out-of-scope topic cleanly declined.",
                )

        scored: list[tuple[float, IntentLabel, RouteTarget, bool, tuple[str, ...]]] = []
        for label, route, req_rag, cues in _INTENT_RULES:
            hits = tuple(c for c in cues if c in lowered)
            if hits:
                # Score boosts with multiple distinct domain cues + phrase length specificity
                base = 0.55 + min(0.40, 0.14 * len(hits))
                scored.append((round(base, 4), label, route, req_rag, hits))

        if not scored:
            return IntentClassificationResult(
                primary_intent="general_nutrition_hydration",
                secondary_intents=(),
                confidence=0.25,
                confidence_band="low",
                route_target="general_gemini",
                requires_rag=False,
                detected_language=lang_profile.detected_language,
                matched_signals=(),
                reasoning="Low domain-cue confidence; routed to safe general educational guidance.",
            )

        scored.sort(key=lambda row: (-row[0], -len(row[4]), row[1]))
        top_score, top_label, top_route, top_rag, top_hits = scored[0]
        sec = tuple(row[1] for row in scored[1:4])
        band: ConfidenceBand = "high" if top_score >= 0.7 else ("medium" if top_score >= 0.4 else "low")
        return IntentClassificationResult(
            primary_intent=top_label,
            secondary_intents=sec,
            confidence=min(1.0, top_score),
            confidence_band=band,
            route_target=top_route,
            requires_rag=top_rag,
            detected_language=lang_profile.detected_language,
            matched_signals=top_hits,
            reasoning=f"Matched {len(top_hits)} domain cue(s) routing to '{top_route}'.",
        )
