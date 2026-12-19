"""
NutriCare AI - STEP 35 Doctor Review, Monitoring & Notification Workflow Contracts.

Defines structured, fail-closed payload builders connecting the AI Recommendation Engine
and Multilingual Chatbot to the main NutriCare backend (`users`, `doctors`,
`doctor_patient_assignments`, `health_surveys`, `diet_surveys`) without altering live clinical data.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any


def build_doctor_review_contract(
    *,
    patient_id: str,
    doctor_id: str | None,
    analysis_summary: dict[str, Any],
    food_actions: dict[str, Any],
) -> dict[str, Any]:
    """Build a structured clinician review & approval queue payload."""
    review_items = [
        item for item in food_actions.get("evaluated_foods", [])
        if item.get("review_status") in ("REVIEW_REQUIRED", "BLOCKED")
    ]
    return {
        "review_ticket_id": str(uuid.uuid4()),
        "patient_id": patient_id,
        "assigned_doctor_id": doctor_id,
        "approval_state": "PENDING_DOCTOR_REVIEW",
        "patient_release_allowed": False,
        "clinical_use_allowed": False,
        "requires_approved_doctor_role": True,
        "pending_action_count": len(review_items),
        "blocked_food_count": food_actions.get("action_counts", {}).get("BLOCK_OR_AVOID", 0),
        "missing_information": analysis_summary.get("missing_information", []),
        "review_checklist": [
            "Verify patient diagnosis stage and current laboratory values (especially HbA1c, eGFR/potassium if CKD, lipid panel).",
            "Verify full food allergen profile for unverified INDB/USDA database entries.",
            "Review medication-nutrient interactions before signing off any dietary guidance.",
        ],
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
    }


def build_monitoring_and_notification_contract(
    *,
    patient_id: str,
    adherence_report: dict[str, Any],
    language: str = "english",
) -> dict[str, Any]:
    """Build non-clinical dietary monitoring & Android notification contract payload."""
    comp_rate = adherence_report.get("meal_plan_completion_rate")
    title = "NutriCare AI: Research Dietary Log Update"
    message = (
        f"Logged adherence completion rate is {round(comp_rate * 100, 1)}% (descriptive tracking only; pending clinician review)."
        if isinstance(comp_rate, (int, float))
        else "Log your daily meals cleanly for clinician-supervised nutritional review."
    )
    return {
        "notification_id": str(uuid.uuid4()),
        "patient_id": patient_id,
        "notification_type": "DIETARY_MONITORING_SUMMARY",
        "language": language,
        "title": title,
        "message": message,
        "adherence_snapshot": adherence_report,
        "experimental_ml_predictions_used": False,
        "clinical_use_allowed": False,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }
