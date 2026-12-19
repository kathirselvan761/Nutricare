"""
NutriCare AI - STEP 35 Food Retention, Modification, Reduction, Replacement & Safety Action Engine.

Evaluates each logged patient food against:
1. Allergen safety gate (NOT_ESTABLISHED -> BLOCK_OR_AVOID; matching allergen -> BLOCK_OR_AVOID)
2. Contraindication gates (CKD missing stage/labs -> REVIEW_REQUIRED; medications -> REVIEW_REQUIRED note)
3. Condition-specific nutrient concerns (e.g. sodium_mg in hypertension, carbohydrate_g / added_sugar_g in diabetes,
   saturated_fat_g in cholesterol/MASLD, energy_kcal in obesity, potassium/phosphorus in CKD)
4. Substitution knowledge (`food_alternatives.json`) and preparation guidance

Always fails closed (`clinical_use_allowed=False`, `doctor_review_required=True`).
"""

from __future__ import annotations

from typing import Any

from disease_rule_engine import DiseaseRuleEngine, normalize as normalize_rule_key
from food_substitution import generate_substitutions
from safety_filter import filter_food_safety


ACTION_RETAIN = "RETAIN_CANDIDATE"
ACTION_MODIFY = "MODIFY_CANDIDATE"
ACTION_REDUCE = "REDUCE_CANDIDATE"
ACTION_REPLACE = "REPLACE_CANDIDATE"
ACTION_BLOCK = "BLOCK_OR_AVOID"

_CONCERN_THRESHOLDS_PROVISIONAL_PER_LOG = {
    "sodium_mg": ("high_sodium_awareness", 400.0, "Reduce salt/pickles or switch to low-sodium preparation."),
    "added_sugar_g": ("added_sugar_awareness", 5.0, "Reduce added sugar or replace with unsweetened option."),
    "free_sugar_g": ("free_sugar_awareness", 5.0, "Reduce free sugar per WHO sugar threshold awareness."),
    "saturated_fat_g": ("saturated_fat_awareness", 5.0, "Modify cooking fat / reduce saturated fat intake."),
    "carbohydrate_g": ("carbohydrate_portion_awareness", 35.0, "Reduce refined carbohydrate portion size or pair with fiber."),
    "energy_kcal": ("calorie_density_awareness", 350.0, "Moderate portion size depending on overall daily plan."),
    "potassium_mg": ("renal_potassium_review", 300.0, "Requires CKD stage/serum potassium review before retaining."),
    "phosphorus_mg": ("renal_phosphorus_review", 150.0, "Requires CKD stage/serum phosphorus review before retaining."),
}

_MODIFIABLE_PREP_KEYWORDS = ("fried", "deep", "ghee", "butter", "salty", "sweetened", "parotta", "refined", "sugary")


def evaluate_logged_food_actions(
    profile: dict[str, Any],
    analysed_foods: list[dict[str, Any]],
    catalogue: list[dict[str, Any]],
    *,
    engine: DiseaseRuleEngine | None = None,
) -> dict[str, Any]:
    """Classify each current logged food into RETAIN, MODIFY, REDUCE, REPLACE, or BLOCK_OR_AVOID."""
    rule_engine = engine if engine is not None else DiseaseRuleEngine()
    food_by_id = {str(item.get("food_id")): item for item in catalogue if item.get("food_id") is not None}
    conditions_norm = [normalize_rule_key(c) for c in profile.get("diagnosed_conditions", [])]
    has_ckd = any("kidney" in c or "ckd" in c for c in conditions_norm)
    ckd_missing = has_ckd and (not profile.get("disease_severity_or_stage") or not profile.get("laboratory_values"))
    has_meds = bool(profile.get("current_medications"))

    actions: list[dict[str, Any]] = []
    counts = {
        ACTION_RETAIN: 0,
        ACTION_MODIFY: 0,
        ACTION_REDUCE: 0,
        ACTION_REPLACE: 0,
        ACTION_BLOCK: 0,
    }

    for entry in analysed_foods:
        fname = str(entry.get("food_name", ""))
        match_status = entry.get("match_status", "UNMATCHED")
        substitutions = generate_substitutions(fname, catalogue)

        if match_status != "MATCHED":
            action = ACTION_REPLACE if substitutions else ACTION_BLOCK
            counts[action] += 1
            actions.append({
                "food_name": fname,
                "match_status": match_status,
                "recommended_action": action,
                "review_status": "REVIEW_REQUIRED",
                "evidence_status": "SOFTWARE_SAFETY_INFRASTRUCTURE",
                "reason": "Food could not be uniquely matched in the verified nutrition catalogue.",
                "modifications": [],
                "alternatives": substitutions,
                "clinical_use_allowed": False,
            })
            continue

        food_record = food_by_id.get(str(entry.get("food_id")), {})
        safety = filter_food_safety(profile, food_record)
        rule_eval = rule_engine.evaluate_food(profile, food_record)

        if not safety["eligible"] or rule_eval.get("action") == "AVOID":
            counts[ACTION_BLOCK] += 1
            actions.append({
                "food_name": fname,
                "food_id": entry.get("food_id"),
                "match_status": match_status,
                "recommended_action": ACTION_BLOCK,
                "review_status": "BLOCKED",
                "evidence_status": "SOFTWARE_SAFETY_INFRASTRUCTURE",
                "reason": safety.get("reason") or rule_eval.get("reason"),
                "warnings": safety.get("warnings", []),
                "modifications": [alt["alternative"] for alt in substitutions],
                "alternatives": substitutions,
                "clinical_use_allowed": False,
            })
            continue

        nutrients = entry.get("nutrients") or {}
        prep = str(entry.get("preparation_method") or "").casefold()
        triggered_notes: list[str] = []
        high_concern_flag = False
        for nut_key, (_tag, limit, note) in _CONCERN_THRESHOLDS_PROVISIONAL_PER_LOG.items():
            val = nutrients.get(nut_key)
            if isinstance(val, (int, float)) and val > limit:
                high_concern_flag = True
                triggered_notes.append(f"{nut_key}={round(float(val), 2)} (> provisional awareness marker {limit}): {note}")

        prep_modifiable = any(k in prep or k in fname.casefold() for k in _MODIFIABLE_PREP_KEYWORDS)

        if ckd_missing:
            recommended_action = ACTION_REDUCE if high_concern_flag else ACTION_MODIFY
            triggered_notes.append("CKD safety gate: stage and laboratory values required for clinician review.")
        elif substitutions and high_concern_flag:
            recommended_action = ACTION_REPLACE
        elif high_concern_flag:
            recommended_action = ACTION_REDUCE
        elif prep_modifiable:
            recommended_action = ACTION_MODIFY
            triggered_notes.append("Modify cooking method/preparation (prefer steamed/boiled with minimal added fat/salt).")
        else:
            recommended_action = ACTION_RETAIN

        if has_meds:
            triggered_notes.append("Active medications present: clinician/pharmacist dietary review required.")

        counts[recommended_action] += 1
        actions.append({
            "food_name": fname,
            "food_id": entry.get("food_id"),
            "match_status": match_status,
            "recommended_action": recommended_action,
            "review_status": "REVIEW_REQUIRED",
            "evidence_status": rule_eval.get("evidence_status", "SYNTHETIC_TEST_RULE"),
            "reason": rule_eval.get("reason"),
            "warnings": triggered_notes,
            "modifications": [n for n in triggered_notes],
            "alternatives": substitutions,
            "missing_nutrients_count": len(entry.get("missing_nutrients") or []),
            "clinical_use_allowed": False,
        })

    return {
        "status": "REVIEW_REQUIRED",
        "mode": "RESEARCH_ONLY",
        "action_counts": counts,
        "evaluated_foods": actions,
        "doctor_review_required": True,
        "clinical_use_allowed": False,
    }
