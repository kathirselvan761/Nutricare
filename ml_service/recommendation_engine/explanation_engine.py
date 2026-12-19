from disease_explanation import explain_disease
from nutrition_explanation import explain_food


def explain_complete(profile, recommendation=None):
    disease_explanations = []
    for condition in profile.get("diagnosed_conditions", []):
        disease_explanations.append(explain_disease(condition))

    food_explanations = []
    if recommendation:
        for candidate in recommendation.get("recommendations", []):
            food_explanations.append(
                explain_food(candidate.get("food", {}))
            )

    return {
        "status": "RESEARCH_EXPLANATION",
        "disease_explanations": disease_explanations,
        "food_explanations": food_explanations,
        "general_medical_information": (
            "General disease information is sourced from the supplied "
            "MedlinePlus knowledge base."
        ),
        "patient_specific_observations": (
            "No individual disease causation is inferred."
        ),
        "uncertainty": (
            "Clinical thresholds and source-grounded nutrition rules "
            "remain under review."
        ),
        "clinical_use_allowed": False,
    }
