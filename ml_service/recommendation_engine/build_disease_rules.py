import json

from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONFIG_FILE = ROOT / "config" / "disease_nutrition_rules.json"
KNOWLEDGE_DIR = ROOT / "recommendation_engine" / "knowledge_base"
KNOWLEDGE_DIR.mkdir(parents=True, exist_ok=True)


def write_json(path, data):
    path.write_text(
        json.dumps(data, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )


def build_rules(config):
    rules = []
    for disease_id, definition in config["disease_rules"].items():
        required_nutrients = definition.get("required_nutrients", [])
        rules.append(
            {
                "rule_id": f"{disease_id}_prototype_review",
                "disease_id": disease_id,
                "rule_description": (
                    "Prototype review rule for "
                    f"{definition['display_name']}."
                ),
                "applicable_population": "ALL",
                "required_patient_information": [
                    "diagnosed_conditions",
                    "disease_severity_or_stage",
                    "laboratory_values",
                    "current_medications",
                    "allergies",
                ],
                "food_or_nutrient_condition": required_nutrients,
                "recommendation_action": "REVIEW_REQUIRED",
                "severity": "REVIEW_REQUIRED",
                "explanation": (
                    "The existing prototype identifies nutrients that "
                    "require review, but no verified clinical threshold "
                    "or source-grounded action is available."
                ),
                "source_url": "",
                "source_document": "config/disease_nutrition_rules.json",
                "source_publication_date": None,
                "evidence_status": "SYNTHETIC_TEST_RULE",
                "clinical_review_status": "REQUIRED",
                "rule_status": "PROTOTYPE_ONLY",
                "clinical_thresholds": {},
                "review_notes": definition.get("review_notes", []),
            }
        )
    return rules


def build_alternatives():
    return {
        "metadata": {
            "evidence_status": "SYNTHETIC_TEST_ONLY",
            "clinical_review_status": "REQUIRED",
            "notice": (
                "These alternatives are software test fixtures, not "
                "verified clinical recommendations."
            ),
        },
        "alternatives": {
            "sugar": [
                {
                    "alternative": "unsweetened beverage",
                    "status": "REVIEW_REQUIRED",
                    "evidence_status": "SYNTHETIC_TEST_ONLY",
                }
            ],
            "white rice": [
                {
                    "alternative": "brown rice",
                    "status": "REVIEW_REQUIRED",
                    "evidence_status": "SYNTHETIC_TEST_ONLY",
                }
            ],
            "parotta": [
                {
                    "alternative": "whole-wheat roti",
                    "status": "REVIEW_REQUIRED",
                    "evidence_status": "SYNTHETIC_TEST_ONLY",
                }
            ],
        },
    }


def build_contraindications():
    return {
        "metadata": {
            "evidence_status": "SOFTWARE_SAFETY_INFRASTRUCTURE",
            "clinical_review_status": "REQUIRED",
        },
        "rules": [
            {
                "rule_id": "ckd_missing_stage",
                "disease_id": "chronic_kidney_disease",
                "condition": "disease_severity_or_stage_missing",
                "action": "REVIEW_REQUIRED",
                "severity": "REVIEW_REQUIRED",
                "explanation": (
                    "CKD stage and laboratory context are required before "
                    "protein, potassium, phosphorus or fluid guidance."
                ),
                "evidence_status": "SOFTWARE_SAFETY_INFRASTRUCTURE",
            },
            {
                "rule_id": "medication_context_missing",
                "condition": "current_medications_present",
                "action": "REVIEW_REQUIRED",
                "severity": "REVIEW_REQUIRED",
                "explanation": (
                    "Medication-related dietary precautions require "
                    "qualified review."
                ),
                "evidence_status": "SOFTWARE_SAFETY_INFRASTRUCTURE",
            },
            {
                "rule_id": "unknown_allergen",
                "condition": "allergen_status_unknown",
                "action": "BLOCK",
                "severity": "HARD_SAFETY",
                "explanation": (
                    "Unknown allergen status is blocked rather than "
                    "assumed safe."
                ),
                "evidence_status": "SOFTWARE_SAFETY_INFRASTRUCTURE",
            },
        ],
    }


def main():
    config = json.loads(
        CONFIG_FILE.read_text(encoding="utf-8-sig")
    )
    rules = build_rules(config)
    write_json(
        KNOWLEDGE_DIR / "disease_nutrition_rules.json",
        {
            "metadata": {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "evidence_status": "SYNTHETIC_TEST_RULES",
                "clinical_review_status": "REQUIRED",
                "clinical_use_allowed": False,
                "notice": (
                    "Prototype rules have no verified clinical thresholds "
                    "and must not be presented as clinical guidance."
                ),
            },
            "rules": rules,
        },
    )
    write_json(
        KNOWLEDGE_DIR / "food_alternatives.json",
        build_alternatives(),
    )
    write_json(
        KNOWLEDGE_DIR / "contraindication_rules.json",
        build_contraindications(),
    )
    print(f"Disease nutrition rules built: {len(rules)}")


if __name__ == "__main__":
    main()
