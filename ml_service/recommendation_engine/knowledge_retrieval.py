import json
import re

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE_DIR = ROOT / "recommendation_engine" / "knowledge_base"


def normalize(value):
    return re.sub(r"[^a-z0-9]+", " ", str(value).strip().lower()).strip()


def load_json(filename):
    with (KNOWLEDGE_DIR / filename).open(
        "r",
        encoding="utf-8-sig",
    ) as file:
        return json.load(file)


def detect_intent(query):
    value = normalize(query)
    if any(term in value for term in ["medicine", "medication", "dosage"]):
        return "MEDICATION_REQUEST"
    if any(term in value for term in ["alternative", "replace", "substitute"]):
        return "FOOD_ALTERNATIVE"
    if any(term in value for term in ["food", "diet", "eat", "nutrition"]):
        return "FOOD_INFORMATION"
    if any(term in value for term in ["cause", "risk", "symptom", "develop"]):
        return "DISEASE_INFORMATION"
    return "GENERAL"


def retrieve_disease(query):
    aliases = load_json("disease_aliases.json")
    disease_information = load_json("disease_information.json")
    query_normalized = normalize(query)
    matches = []
    for alias, disease_id in aliases.items():
        alias_normalized = normalize(alias)
        if alias_normalized and alias_normalized in query_normalized:
            matches.append(disease_id)
    for disease_id in disease_information:
        id_normalized = normalize(disease_id)
        if id_normalized and id_normalized in query_normalized:
            matches.append(disease_id)
    if not matches:
        return None
    disease_id = sorted(set(matches))[0]
    return disease_information[disease_id]
