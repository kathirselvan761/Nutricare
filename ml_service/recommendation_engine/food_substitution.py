import re

from disease_rule_engine import DiseaseRuleEngine
from food_matching import match_food


def normalize(value):
    return re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower()).strip("_")


def generate_substitutions(current_food_name, catalogue):
    engine = DiseaseRuleEngine()
    alternatives = engine.get_alternatives(current_food_name)
    substitutions = []
    for alternative in alternatives:
        match = match_food(alternative["alternative"], catalogue)
        substitutions.append(
            {
                "current_food": current_food_name,
                "alternative": alternative["alternative"],
                "match_status": match["match_status"],
                "matched_food": (
                    match["food"].get("food_name")
                    if match["food"] is not None
                    else None
                ),
                "evidence_status": alternative["evidence_status"],
                "review_status": alternative["status"],
                "clinical_use_allowed": False,
            }
        )
    return substitutions
