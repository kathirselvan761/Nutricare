import json
import re

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE_DIR = ROOT / "recommendation_engine" / "knowledge_base"


def normalize(value):
    return re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower()).strip("_")


def load_json(filename):
    with (KNOWLEDGE_DIR / filename).open(
        "r",
        encoding="utf-8-sig",
    ) as file:
        return json.load(file)


def _resolve_disease_id(disease_name, disease_information, aliases):
    raw = str(disease_name).strip().lower()
    normalized_space = re.sub(r"[^a-z0-9]+", " ", raw).strip()
    normalized_underscore = normalize(raw)
    normalized_aliases = {
        normalize(alias): target
        for alias, target in aliases.items()
    }
    for candidate in (raw, normalized_space, normalized_underscore):
        if candidate in disease_information:
            return candidate
        if candidate in aliases:
            return aliases[candidate]
        if candidate in normalized_aliases:
            return normalized_aliases[candidate]
    return None


def explain_disease(disease_name):
    disease_information = load_json("disease_information.json")
    aliases = load_json("disease_aliases.json")
    disease_id = _resolve_disease_id(
        disease_name,
        disease_information,
        aliases,
    )
    if disease_id is None:
        return {
            "status": "INSUFFICIENT_EVIDENCE",
            "disease_name": disease_name,
            "explanation": "No supported disease knowledge was found.",
            "source_reference": None,
            "clinical_use_allowed": False,
        }

    record = disease_information[disease_id]
    return {
        "status": "GENERAL_INFORMATION",
        "disease_id": disease_id,
        "disease_name": record["disease_name"],
        "description": record["disease_description"],
        "general_mechanism": record["source_summary"],
        "known_causes": record["general_causes"],
        "known_risk_factors": record["risk_factors"],
        "common_symptoms": record["common_symptoms"],
        "nutrition_considerations": record[
            "nutrition_considerations"
        ],
        "source_reference": record["source_reference"],
        "source_title": record["source_title"],
        "source_publication_date": record[
            "source_publication_date"
        ],
        "evidence_status": record["evidence_status"],
        "review_status": record["review_status"],
        "individual_causation_notice": record[
            "individual_causation_notice"
        ],
        "clinical_use_allowed": False,
    }
