from chatbot_safety import check_chatbot_safety
from knowledge_retrieval import detect_intent, retrieve_disease


def chatbot_response(query):
    safety = check_chatbot_safety(query)
    if safety["status"] != "SAFE_TO_RETRIEVE":
        return {
            "status": safety["status"],
            "response": safety["response"],
            "source_reference": None,
            "clinical_use_allowed": False,
        }

    intent = detect_intent(query)
    disease = retrieve_disease(query)
    if disease is not None:
        if intent == "FOOD_INFORMATION":
            response = (
                f"{disease['disease_name']} general information: "
                f"{disease['disease_description']} "
                "Nutrition decisions require qualified review."
            )
        else:
            response = (
                f"{disease['disease_name']}: "
                f"{disease['disease_description']} "
                f"{disease['source_summary']}"
            )
        return {
            "status": "SOURCE_GROUNDED_GENERAL_INFORMATION",
            "intent": intent,
            "response": response,
            "source_reference": disease["source_reference"],
            "source_title": disease["source_title"],
            "evidence_status": disease["evidence_status"],
            "clinical_use_allowed": False,
        }

    return {
        "status": "INSUFFICIENT_EVIDENCE",
        "intent": intent,
        "response": (
            "No source-grounded knowledge was found for this question. "
            "Consult a qualified clinician for individualized guidance."
        ),
        "source_reference": None,
        "clinical_use_allowed": False,
    }
