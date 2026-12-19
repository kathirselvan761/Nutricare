"""
NutriCare AI - STEP 35 Bridge to D:\\NutriCare_AI_ML Recommendation Engine & Unified DB.

Safely imports and executes the independent recommendation engine, unified nutrition
database (1,512 records), food action evaluator, daily/weekly planner, and adherence
contracts without bypassing any fail-closed allergen or clinical safety rules.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any


DEFAULT_ML_REPO_DIR = Path(os.getenv("NUTRICARE_ML_REPO_DIR", r"D:\NutriCare_AI_ML"))


class RecommendationBridge:
    """Lazy loader & safe bridge to D:\\NutriCare_AI_ML\\recommendation_engine."""

    def __init__(
        self,
        *,
        ml_repo_dir: Path | None = None,
        catalogue_override: list[dict[str, Any]] | None = None,
    ) -> None:
        self.ml_repo_dir = Path(ml_repo_dir) if ml_repo_dir is not None else DEFAULT_ML_REPO_DIR
        self.engine_dir = self.ml_repo_dir / "recommendation_engine"
        self.unified_csv_path = self.ml_repo_dir / "data" / "processed" / "recommendation" / "unified_food_nutrition.csv"
        self._catalogue_override = catalogue_override
        self._catalogue_cache: list[dict[str, Any]] | None = None

    @property
    def is_available(self) -> bool:
        return self.engine_dir.is_dir() and (
            self._catalogue_override is not None or self.unified_csv_path.is_file()
        )

    def _ensure_sys_path(self) -> None:
        if not self.engine_dir.is_dir():
            raise FileNotFoundError(f"Recommendation engine directory not found: {self.engine_dir}")
        s_path = str(self.engine_dir)
        if s_path not in sys.path:
            sys.path.insert(0, s_path)

    def get_catalogue(self) -> list[dict[str, Any]]:
        if self._catalogue_override is not None:
            return self._catalogue_override
        if self._catalogue_cache is not None:
            return self._catalogue_cache
        if not self.unified_csv_path.is_file():
            return []

        import csv

        rows: list[dict[str, Any]] = []
        numeric_cols = {
            "serving_size_g", "no_of_servings", "energy_kcal", "protein_g",
            "carbohydrate_g", "fat_g", "fiber_g", "total_sugar_g", "free_sugar_g",
            "added_sugar_g", "saturated_fat_g", "sodium_mg", "potassium_mg",
            "phosphorus_mg", "calcium_mg", "iron_mg", "cholesterol_mg",
        }
        with self.unified_csv_path.open("r", encoding="utf-8", errors="replace", newline="") as fh:
            reader = csv.DictReader(fh)
            for raw in reader:
                item: dict[str, Any] = {}
                for k, v in raw.items():
                    if v is None or v == "":
                        item[k] = None
                    elif k in numeric_cols:
                        try:
                            item[k] = float(v)
                        except ValueError:
                            item[k] = None
                    else:
                        item[k] = v
                rows.append(item)
        self._catalogue_cache = rows
        return rows

    def run_complete_pipeline(
        self,
        *,
        profile_payload: dict[str, Any],
        food_logs: list[dict[str, Any]],
        planned_meals: list[dict[str, Any]] | None = None,
        completed_meals: list[dict[str, Any]] | None = None,
        language: str = "english",
    ) -> dict[str, Any]:
        """Execute profile processing, food analysis, actions, meal plans, and contracts."""
        if not self.engine_dir.is_dir():
            return {
                "available": False,
                "database_record_count": 0,
                "patient_profile_summary": {"profile": profile_payload, "missing_information": ["External recommendation engine unavailable."]},
                "current_food_analysis": {"status": "ENGINE_UNAVAILABLE", "analysed_foods": [], "missing_information": []},
                "food_actions": {"status": "ENGINE_UNAVAILABLE", "action_counts": {}, "evaluated_foods": [], "clinical_use_allowed": False},
                "recommendations": {"status": "INSUFFICIENT_EVIDENCE", "recommendations": [], "blocked_candidates": [], "clinical_use_allowed": False},
                "daily_meal_plan": {"status": "INSUFFICIENT_EVIDENCE", "meals": [], "clinical_use_allowed": False},
                "weekly_meal_plan": {"status": "INSUFFICIENT_EVIDENCE", "days": [], "clinical_use_allowed": False},
                "doctor_review_contract": {"approval_state": "PENDING_DOCTOR_REVIEW", "clinical_use_allowed": False},
                "monitoring_notification_contract": {"notification_type": "DIETARY_MONITORING_SUMMARY", "clinical_use_allowed": False},
            }

        self._ensure_sys_path()
        from adherence_monitoring import calculate_descriptive_adherence
        from current_food_analysis import analyze_current_food
        from food_action_engine import evaluate_logged_food_actions
        from food_recommendation import recommend_foods
        from meal_plan_generator import generate_daily_meal_plan
        from patient_profile import process_patient_profile
        from weekly_meal_planner import generate_weekly_meal_plan
        from workflow_contracts import (
            build_doctor_review_contract,
            build_monitoring_and_notification_contract,
        )

        catalogue = self.get_catalogue()
        profile_summary = process_patient_profile(profile_payload)
        prof_data = profile_summary["profile"]
        analysis = analyze_current_food(prof_data, food_logs, catalogue)
        actions = evaluate_logged_food_actions(prof_data, analysis.get("analysed_foods", []), catalogue)
        recs = recommend_foods(prof_data, food_logs, catalogue)
        daily = generate_daily_meal_plan(prof_data, food_logs, catalogue)
        weekly = generate_weekly_meal_plan(prof_data, food_logs, catalogue)
        doctor_contract = build_doctor_review_contract(
            patient_id=prof_data["patient_identifier"],
            doctor_id=None,
            analysis_summary=analysis,
            food_actions=actions,
        )
        adherence = calculate_descriptive_adherence(
            planned_meals or [],
            completed_meals or [],
        )
        notif_contract = build_monitoring_and_notification_contract(
            patient_id=prof_data["patient_identifier"],
            adherence_report=adherence,
            language=language,
        )
        return {
            "available": True,
            "database_record_count": len(catalogue),
            "patient_profile_summary": profile_summary,
            "current_food_analysis": analysis,
            "food_actions": actions,
            "recommendations": recs,
            "daily_meal_plan": daily,
            "weekly_meal_plan": weekly,
            "doctor_review_contract": doctor_contract,
            "monitoring_notification_contract": notif_contract,
        }
