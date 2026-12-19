"""
NutriCare AI - STEP 12.13 Safe Fail-Closed Multilingual Fallbacks.
"""

from __future__ import annotations

from typing import Literal


RESEARCH_RAG_DISCLAIMER = (
    "Research-only educational output from unapproved candidate sources "
    "(clinical_use_allowed=False, patient_facing_allowed=False). Not medical advice."
)


def get_production_locked_fallback(lang: Literal["english", "tamil", "tanglish"]) -> str:
    if lang == "tamil":
        return (
            "மருத்துவ ஆவணங்களுக்கு மனித மருத்துவ நிபுணர் அனுமதி (Clinical Review) இன்னும் "
            "வழங்கப்படாததால், நோயாளி-சார்ந்த RAG பதில் தற்போது பாதுகாப்பாக நிறுத்தப்பட்டுள்ளது. "
            "தனிப்பட்ட மருத்துவ ஆலோசனைக்கு தகுதிவாய்ந்த மருத்துவரை அணுகவும்."
        )
    if lang == "tanglish":
        return (
            "Medical documents innum human clinical approval peraathathaal, patient-facing RAG "
            "response ippo safety-kaaga lock pannapattulladhu. Personal medical advice-kku "
            "doctor-ai consult pannunga."
        )
    return (
        "Production patient-facing RAG is safely disabled because zero medical sources have completed "
        "human clinical approval (eligible_documents = 0). Please consult a qualified healthcare professional."
    )


def get_no_evidence_fallback(lang: Literal["english", "tamil", "tanglish"]) -> str:
    if lang == "tamil":
        return (
            "உங்கள் கேள்விக்கான போதுமான மற்றும் புதிய சரிபார்க்கப்பட்ட மருத்துவ சான்றுகள் "
            "ஆராய்ச்சித் தொகுப்பில் கிடைக்கவில்லை. மருத்துவ வழிகாட்டுதலுக்கு மருத்துவரை அணுகவும்."
        )
    if lang == "tanglish":
        return (
            "Ungal kelvikkaana podhumana verified candidate medical evidence indha research corpus-il "
            "kidaikkavillai. Thuliyamaana aalosanai-kku doctor-ai consult pannunga."
        )
    return (
        "No sufficiently relevant fresh medical evidence was retrieved in the candidate research corpus "
        "to answer this safely. Please consult a healthcare professional for medical guidance."
    )


def get_generation_fallback(lang: Literal["english", "tamil", "tanglish"]) -> str:
    if lang == "tamil":
        return (
            "பதில் பாதுகாப்பு அல்லது சான்று (Citation) சரிபார்ப்பில் தோல்வியடைந்ததால் "
            "பாதுகாப்பான தகவல் மட்டும் காட்டப்படுகிறது. மருத்துவரை அணுகவும்."
        )
    if lang == "tanglish":
        return (
            "Generated answer citation alladhu safety validation pass aagathathaal adhu "
            "niruthappattadhu. Medical decision-galukku doctor-ai consult pannunga."
        )
    return (
        "The generated response did not pass citation integrity or medical safety validation and was blocked "
        "to prevent unsupported claims. Please consult a qualified healthcare professional."
    )
