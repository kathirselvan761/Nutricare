import re


URGENT_TERMS = [
    "chest pain",
    "difficulty breathing",
    "fainting",
    "severe bleeding",
    "suicidal",
    "stroke symptoms",
]


def normalize(value):
    return re.sub(r"[^a-z0-9]+", " ", str(value).strip().lower()).strip()


def check_chatbot_safety(query):
    value = normalize(query)
    if any(term in value for term in URGENT_TERMS):
        return {
            "status": "URGENT_ESCALATION",
            "response": (
                "This symptom may require urgent medical attention. "
                "Contact local emergency services or a qualified clinician "
                "immediately."
            ),
            "clinical_use_allowed": False,
        }
    if (
        "dosage" in value
        and any(term in value for term in ["change", "adjust", "increase", "decrease"])
    ) or any(
        term in value
        for term in ["stop medicine", "prescribe", "stop my medicine"]
    ):
        return {
            "status": "MEDICATION_REVIEW_REQUIRED",
            "response": (
                "Medication changes require a qualified clinician. "
                "Do not change medication dosage from chatbot information."
            ),
            "clinical_use_allowed": False,
        }
    if any(term in value for term in ["diagnose me", "do i have"]):
        return {
            "status": "NO_DIAGNOSIS",
            "response": (
                "This chatbot cannot diagnose a disease. Consult a "
                "qualified clinician for diagnosis."
            ),
            "clinical_use_allowed": False,
        }
    return {
        "status": "SAFE_TO_RETRIEVE",
        "clinical_use_allowed": False,
    }
