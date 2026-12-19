import json

from datetime import datetime, timezone
from pathlib import Path

from current_food_analysis import analyze_current_food
from disease_rule_engine import DiseaseRuleEngine
from food_substitution import generate_substitutions
from patient_profile import process_patient_profile
from recommendation_ranker import rank_candidate
from safety_filter import filter_food_safety


ROOT = Path(__file__).resolve().parents[1]
UNIFIED_FILE = (
    ROOT / "data" / "processed" / "recommendation"
    / "unified_food_nutrition.csv"
)


def load_catalogue():
    import pandas as pd

    dataframe = pd.read_csv(UNIFIED_FILE, low_memory=False)
    return dataframe.where(pd.notna(dataframe), None).to_dict("records")


def _extract_profile(profile):
    if "profile" in profile:
        return profile["profile"]
    return process_patient_profile(profile)["profile"]


def recommend_foods(profile, food_logs, catalogue=None):
    profile_data = _extract_profile(profile)
    catalogue = catalogue or load_catalogue()
    current_analysis = analyze_current_food(
        profile_data,
        food_logs,
        catalogue,
    )
    engine = DiseaseRuleEngine()

    candidates = []
    blocked = []
    for food in catalogue:
        safety = filter_food_safety(profile_data, food)
        if not safety["eligible"]:
            blocked.append(
                {
                    "food_name": food.get("food_name"),
                    "food_id": food.get("food_id"),
                    "status": "BLOCKED",
                    "safety": safety,
                }
            )
            continue

        rule_evaluation = engine.evaluate_food(profile_data, food)
        ranking = rank_candidate(profile_data, food)
        candidates.append(
            {
                "food_id": food.get("food_id"),
                "food_name": food.get("food_name"),
                "source_reference": food.get("source_reference"),
                "food": food,
                "status": rule_evaluation["status"],
                "action": rule_evaluation["action"],
                "rule_evaluation": rule_evaluation,
                "ranking": ranking,
                "clinical_use_allowed": False,
            }
        )

    candidates.sort(
        key=lambda item: item["ranking"]["score"],
        reverse=True,
    )

    alternatives = []
    for item in current_analysis["analysed_foods"]:
        if item.get("match_status") == "MATCHED":
            alternatives.extend(
                generate_substitutions(
                    item["food_name"],
                    catalogue,
                )
            )

    return {
        "status": (
            "REVIEW_REQUIRED"
            if candidates
            else "INSUFFICIENT_EVIDENCE"
        ),
        "mode": "RESEARCH_ONLY",
        "request_id": None,
        "patient_profile": profile_data,
        "current_food_analysis": current_analysis,
        "recommendations": candidates,
        "blocked_candidates": blocked,
        "food_alternatives": alternatives,
        "missing_information": current_analysis[
            "missing_information"
        ],
        "safety_warnings": [
            "Allergen status is not established for the unified database.",
            "Disease-specific thresholds have not been clinically reviewed.",
        ],
        "doctor_review_required": True,
        "clinical_use_allowed": False,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
