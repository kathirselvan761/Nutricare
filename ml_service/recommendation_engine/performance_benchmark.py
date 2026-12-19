import json
import subprocess
import sys
import time
import tracemalloc

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from chatbot_engine import chatbot_response
from food_matching import match_food
from food_recommendation import recommend_foods
from meal_plan_generator import generate_daily_meal_plan
from nutrient_calculation import calculate_nutrients


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "recommendation"
REPORT_DIR.mkdir(parents=True, exist_ok=True)


def timed(function):
    start = time.perf_counter()
    result = function()
    return result, time.perf_counter() - start


def build_catalogue():
    return [
        {
            "food_id": "TEST:001",
            "food_name": "Idli",
            "aliases": "[]",
            "nutrition_basis": "per_100g",
            "serving_size_g": 80,
            "serving_unit": "piece",
            "energy_kcal": 160,
            "protein_g": 5,
            "carbohydrate_g": 30,
            "fat_g": 2,
            "fiber_g": 2,
            "allergen_status": "ESTABLISHED",
            "allergens": "",
            "diet_type": "vegetarian",
            "cuisine_type": "Indian",
            "research_eligibility": "ELIGIBLE_RESEARCH",
            "source_reference": "Synthetic test fixture",
        }
    ]


def main():
    tracemalloc.start()
    unified_path = (
        ROOT / "data" / "processed" / "recommendation"
        / "unified_food_nutrition.csv"
    )
    dataframe, dataset_seconds = timed(
        lambda: pd.read_csv(unified_path, low_memory=False)
    )

    catalogue = build_catalogue()
    _, search_seconds = timed(
        lambda: match_food("Idli", catalogue)
    )
    _, nutrient_seconds = timed(
        lambda: calculate_nutrients(catalogue[0], 160)
    )

    profile = {
        "patient_identifier": "benchmark-patient",
        "age": 45,
        "height_cm": 170,
        "weight_kg": 85,
        "diagnosed_conditions": ["Type 2 Diabetes"],
        "dietary_preferences": ["vegetarian"],
        "cuisine_preference": ["Indian"],
    }
    food_logs = [
        {
            "meal_date": "2026-12-17",
            "meal_type": "breakfast",
            "food_name": "Idli",
            "quantity": 160,
            "quantity_unit": "g",
        }
    ]
    _, recommendation_seconds = timed(
        lambda: recommend_foods(
            profile,
            food_logs,
            catalogue,
        )
    )
    _, meal_plan_seconds = timed(
        lambda: generate_daily_meal_plan(
            profile,
            food_logs,
            catalogue,
        )
    )
    _, chatbot_seconds = timed(
        lambda: chatbot_response("What is type 2 diabetes?")
    )

    startup_script = (
        "import sys; "
        f"sys.path.insert(0, r'{ROOT / 'deployment'}'); "
        "import main"
    )
    startup_start = time.perf_counter()
    subprocess.run(
        [sys.executable, "-c", startup_script],
        check=True,
        capture_output=True,
        text=True,
    )
    startup_seconds = time.perf_counter() - startup_start

    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "dataset_loading_seconds": round(dataset_seconds, 6),
        "unified_record_count": len(dataframe),
        "food_search_seconds": round(search_seconds, 6),
        "nutrient_calculation_seconds": round(nutrient_seconds, 6),
        "recommendation_seconds": round(recommendation_seconds, 6),
        "meal_plan_seconds": round(meal_plan_seconds, 6),
        "chatbot_seconds": round(chatbot_seconds, 6),
        "application_startup_seconds": round(startup_seconds, 6),
        "traced_memory_current_bytes": _,
        "traced_memory_peak_bytes": peak,
        "measurement_scope": "LOCAL_SYNTHETIC_BENCHMARK",
        "clinical_use_allowed": False,
    }
    (REPORT_DIR / "performance_benchmark.json").write_text(
        json.dumps(report, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )
    print("Performance benchmark generated.")


if __name__ == "__main__":
    main()
