import json
import re

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE_DIR = ROOT / "recommendation_engine" / "knowledge_base"


def normalize(value):
    return re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower()).strip("_")


def load_json(filename):
    path = KNOWLEDGE_DIR / filename
    with path.open("r", encoding="utf-8-sig") as file:
        return json.load(file)


class DiseaseRuleEngine:
    def __init__(self):
        self.rules_document = load_json("disease_nutrition_rules.json")
        self.aliases = load_json("disease_aliases.json")
        self.alternatives = load_json("food_alternatives.json")
        self.contraindications = load_json("contraindication_rules.json")
        self.rules = {
            rule["disease_id"]: rule
            for rule in self.rules_document["rules"]
        }
        self._normalized_aliases = {
            normalize(alias): disease_id
            for alias, disease_id in self.aliases.items()
        }
        self._known_disease_ids = set(self.rules.keys()) | set(self.aliases.values())

    def _resolve_condition(self, condition):
        value = str(condition).strip().lower()
        normalized_value = normalize(value)
        for candidate in (value, normalized_value):
            if candidate in self.aliases:
                return self.aliases[candidate]
            if candidate in self._normalized_aliases:
                return self._normalized_aliases[candidate]
            if candidate in self._known_disease_ids:
                return candidate
        return None

    def resolve_disease_ids(self, conditions):
        disease_ids = []
        for condition in conditions:
            disease_id = self._resolve_condition(condition)
            if disease_id is not None:
                disease_ids.append(disease_id)
        return sorted(set(disease_ids))

    def evaluate_food(self, profile, food):
        conditions = profile.get("diagnosed_conditions", [])
        disease_ids = self.resolve_disease_ids(conditions)
        unresolved_conditions = [
            condition
            for condition in conditions
            if self._resolve_condition(condition) is None
        ]

        if unresolved_conditions:
            return {
                "status": "REVIEW_REQUIRED",
                "action": "REVIEW_REQUIRED",
                "reason": "Unsupported diagnosed condition.",
                "unresolved_conditions": unresolved_conditions,
                "evidence_status": "UNKNOWN_CONDITION",
                "clinical_use_allowed": False,
            }

        if not disease_ids:
            return {
                "status": "REVIEW_REQUIRED",
                "action": "REVIEW_REQUIRED",
                "reason": "No diagnosed condition could be resolved.",
                "evidence_status": "NO_RULE",
                "clinical_use_allowed": False,
            }

        allergies = {
            normalize(value)
            for value in profile.get("allergies", [])
        }
        allergen_status = normalize(
            food.get("allergen_status", "NOT_ESTABLISHED")
        )
        food_allergens = {
            normalize(value)
            for value in str(food.get("allergens", "")).split(",")
            if value.strip()
        }
        if (
            allergen_status == "not_established"
            or allergies.intersection(food_allergens)
        ):
            return {
                "status": "BLOCKED",
                "action": "AVOID",
                "reason": "Allergen status is unknown or conflicts.",
                "evidence_status": "SOFTWARE_SAFETY_INFRASTRUCTURE",
                "clinical_use_allowed": False,
            }

        if "chronic_kidney_disease" in disease_ids:
            stage = profile.get("disease_severity_or_stage")
            laboratory_values = profile.get("laboratory_values", {})
            if not stage or not laboratory_values:
                return {
                    "status": "REVIEW_REQUIRED",
                    "action": "REVIEW_REQUIRED",
                    "reason": (
                        "CKD stage and laboratory context are required."
                    ),
                    "evidence_status": "SOFTWARE_SAFETY_INFRASTRUCTURE",
                    "clinical_use_allowed": False,
                }

        if profile.get("current_medications"):
            return {
                "status": "REVIEW_REQUIRED",
                "action": "REVIEW_REQUIRED",
                "reason": (
                    "Medication-related dietary precautions require "
                    "qualified review."
                ),
                "evidence_status": "SOFTWARE_SAFETY_INFRASTRUCTURE",
                "clinical_use_allowed": False,
            }

        return {
            "status": "REVIEW_REQUIRED",
            "action": "REVIEW_REQUIRED",
            "reason": (
                "Prototype rule has no verified clinical threshold."
            ),
            "disease_ids": disease_ids,
            "rules": [
                self.rules[disease_id]
                for disease_id in disease_ids
                if disease_id in self.rules
            ],
            "evidence_status": "SYNTHETIC_TEST_RULE",
            "clinical_use_allowed": False,
        }

    def get_alternatives(self, food_name):
        return self.alternatives["alternatives"].get(
            normalize(food_name).replace("_", " "),
            [],
        )
