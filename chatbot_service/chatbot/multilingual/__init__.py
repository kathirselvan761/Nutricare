"""
NutriCare AI - STEP 14 Multilingual Engine (English / Tamil / Tanglish).
"""

from chatbot.multilingual.language_detector import LanguageProfile, detect_language_profile
from chatbot.multilingual.response_policy import MultilingualResponsePolicy, LocalizedFraming
from chatbot.multilingual.term_mapper import map_multilingual_terms

__all__ = [
    "LanguageProfile",
    "detect_language_profile",
    "MultilingualResponsePolicy",
    "LocalizedFraming",
    "map_multilingual_terms",
]
