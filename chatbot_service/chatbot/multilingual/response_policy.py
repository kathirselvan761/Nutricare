"""
NutriCare AI - STEP 14 Multilingual Response Framing & Localization Policy.
"""

from __future__ import annotations

from typing import Literal

from chatbot.multilingual.language_detector import detect_language_profile
from chatbot.rag.source_schemas import RegistryBaseSchema


TargetLang = Literal["english", "tamil", "tanglish"]


class LocalizedFraming(RegistryBaseSchema):
    """Consistent localized UI framing, greeting, refusal, and medical disclaimer."""

    language: TargetLang
    greeting_reply: str
    refusal_clinical_prescribing: str
    refusal_out_of_scope: str
    educational_disclaimer: str


_FRAMINGS: dict[TargetLang, LocalizedFraming] = {
    "english": LocalizedFraming(
        language="english",
        greeting_reply=(
            "Hello! I am NutriCare AI, an educational nutrition and non-communicable disease assistant. "
            "Ask me about balanced Tamil Nadu and Indian meals, diabetes or blood pressure education, BMI, "
            "or healthy food swaps."
        ),
        refusal_clinical_prescribing=(
            "I cannot diagnose medical conditions, change medications, or prescribe insulin or drug dosages. "
            "Please consult your treating doctor or a qualified clinician for personalized medical decisions."
        ),
        refusal_out_of_scope=(
            "I focus strictly on educational nutrition, Indian and Tamil Nadu healthy foods, and lifestyle "
            "information. Please ask a food, health education, or lifestyle question."
        ),
        educational_disclaimer=(
            "Educational research guidance only (clinical_use_allowed=False). Consult a physician for medical advice."
        ),
    ),
    "tamil": LocalizedFraming(
        language="tamil",
        greeting_reply=(
            "வணக்கம்! நான் NutriCare AI — உங்கள் ஆரோக்கிய உணவு மற்றும் மருத்துவக் கல்வி உதவியாளர். "
            "சர்க்கரை நோய், இரத்த அழுத்தம், சமச்சீர் தமிழ்நாடு உணவுகள் மற்றும் ஆரோக்கிய உணவு மாற்றங்கள் குறித்து கேட்கலாம்."
        ),
        refusal_clinical_prescribing=(
            "நோய்களைக் கண்டறியவோ, மருந்துகளின் அளவை மாற்றவோ அல்லது இன்சுலின்/மருந்து அளவை பரிந்துரைக்கவோ என்னால் இயலாது. "
            "தனிப்பட்ட மருத்துவ முடிவுகளுக்கு உங்கள் மருத்துவரை அணுகவும்."
        ),
        refusal_out_of_scope=(
            "நான் ஆரோக்கிய உணவு, தமிழ்நாடு/இந்திய ஊட்டச்சத்து மற்றும் வாழ்க்கை முறை கல்வி குறித்த கேள்விகளுக்கு மட்டுமே "
            "உதவ முடியும்."
        ),
        educational_disclaimer=(
            "இது கல்வி மற்றும் ஆராய்ச்சி நோக்கத்திற்கான தகவல் மட்டுமே (மருத்துவ ஆலோசனை அல்ல)."
        ),
    ),
    "tanglish": LocalizedFraming(
        language="tanglish",
        greeting_reply=(
            "Vanakkam! Naan NutriCare AI — ungal nutrition matrum health education assistant. "
            "Sarkkarai, BP diet, Tamil Nadu healthy foods, BMI illai daily meal ideas pathi kelunga."
        ),
        refusal_clinical_prescribing=(
            "Naan disease diagnose pannaவோ, prescribed medicine stop pannaவோ, illai insulin/tablet dose "
            "podaவோ mudiyaadhu. Medicine matrum treatment decisions-kku ungal doctor-ai consult pannunga."
        ),
        refusal_out_of_scope=(
            "Naan health education, balanced diet, Tamil Nadu/Indian nutrition matrum lifestyle pathi "
            "mattumae help panna mudiyum."
        ),
        educational_disclaimer=(
            "Idhu educational research info mattumae (clinical medical advice illai). Doctor advice-ai follow pannunga."
        ),
    ),
}


class MultilingualResponsePolicy:
    """Resolve user response language and provide verified localized safety/educational text."""

    @staticmethod
    def resolve_language(
        query: str,
        preference: Literal["auto", "english", "tamil", "tanglish"] = "auto",
    ) -> TargetLang:
        if preference in ("english", "tamil", "tanglish"):
            return preference
        detected = detect_language_profile(query).detected_language
        if detected == "tamil":
            return "tamil"
        if detected in ("tanglish", "mixed"):
            return "tanglish"
        return "english"

    @staticmethod
    def get_framing(language: TargetLang) -> LocalizedFraming:
        return _FRAMINGS[language]
