import json

from datetime import datetime, timezone
from pathlib import Path

from chatbot_engine import chatbot_response
from disease_explanation import explain_disease
from explanation_engine import explain_complete
from food_recommendation import recommend_foods
from meal_plan_generator import generate_daily_meal_plan
from weekly_meal_planner import generate_weekly_meal_plan


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "recommendation"
REPORT_DIR.mkdir(parents=True, exist_ok=True)


def write_json(filename, data):
    (REPORT_DIR / filename).write_text(
        json.dumps(data, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )


def build_catalogue():
    foods = [
        ("Idli", "vegetarian", "", "Indian"),
        ("Sambar", "vegetarian", "", "Indian"),
        ("Rice", "vegetarian", "", "Indian"),
        ("Roti", "vegetarian", "", "Indian"),
        ("Curd", "vegetarian", "milk", "Indian"),
        ("Tea", "vegetarian", "", "Indian"),
        ("Biscuits", "vegetarian", "gluten", "Indian"),
        ("Parotta", "vegetarian", "gluten", "Indian"),
        ("Kurma", "vegetarian", "", "Indian"),
    ]
    catalogue = []
    for index, (name, diet, allergens, cuisine) in enumerate(foods):
        catalogue.append(
            {
                "food_id": f"TEST:{index}",
                "food_name": name,
                "aliases": "[]",
                "nutrition_basis": "per_100g",
                "serving_size_g": 100,
                "serving_unit": "g",
                "energy_kcal": 150 + index,
                "protein_g": 5 + index,
                "carbohydrate_g": 25 + index,
                "fat_g": 3 + index,
                "fiber_g": 2 + index,
                "allergen_status": "ESTABLISHED",
                "allergens": allergens,
                "diet_type": diet,
                "cuisine_type": cuisine,
                "research_eligibility": "ELIGIBLE_RESEARCH",
                "source_reference": "Synthetic test fixture",
                "nutrition_source": "Synthetic test fixture",
            }
        )
    return catalogue


def base_profile(condition="Type 2 Diabetes"):
    return {
        "patient_identifier": "synthetic-patient",
        "age": 45,
        "height_cm": 170,
        "weight_kg": 85,
        "diagnosed_conditions": [condition],
        "dietary_preferences": ["vegetarian"],
        "cuisine_preference": ["Indian"],
    }


def build_fixtures():
    common_logs = [
        {
            "meal_date": "2026-12-17",
            "meal_type": "breakfast",
            "food_name": "Idli",
            "quantity": 160,
            "quantity_unit": "g",
        },
        {
            "meal_date": "2026-12-17",
            "meal_type": "lunch",
            "food_name": "Rice",
            "quantity": 200,
            "quantity_unit": "g",
        },
    ]
    fixtures = []
    conditions = [
        "Type 2 Diabetes",
        "Hypertension",
        "MASLD",
        "Obesity",
        "High Cholesterol",
        "Type 2 Diabetes",
    ]
    for index, condition in enumerate(conditions, start=1):
        profile = base_profile(condition)
        if index == 6:
            profile["diagnosed_conditions"] = [
                "Type 2 Diabetes",
                "Hypertension",
            ]
        fixtures.append(
            {
                "fixture_id": f"fixture-{index}",
                "profile": profile,
                "food_logs": common_logs,
            }
        )

    allergy_profile = base_profile()
    allergy_profile["allergies"] = ["milk"]
    fixtures.append(
        {
            "fixture_id": "fixture-7",
            "profile": allergy_profile,
            "food_logs": common_logs,
        }
    )
    fixtures.append(
        {
            "fixture_id": "fixture-8",
            "profile": base_profile(),
            "food_logs": [
                {
                    "meal_date": "2026-12-17",
                    "meal_type": "breakfast",
                    "food_name": "Unknown Food",
                    "quantity": 100,
                    "quantity_unit": "g",
                }
            ],
        }
    )
    missing_quantity = base_profile()
    fixtures.append(
        {
            "fixture_id": "fixture-9",
            "profile": missing_quantity,
            "food_logs": [
                {
                    "meal_date": "2026-12-17",
                    "meal_type": "breakfast",
                    "food_name": "Idli",
                    "quantity": None,
                    "quantity_unit": None,
                }
            ],
        }
    )
    ckd_profile = base_profile("Chronic Kidney Disease")
    ckd_profile["disease_severity_or_stage"] = None
    ckd_profile["laboratory_values"] = {}
    fixtures.append(
        {
            "fixture_id": "fixture-10",
            "profile": ckd_profile,
            "food_logs": common_logs,
        }
    )
    fixtures.append(
        {
            "fixture_id": "fixture-11",
            "profile": base_profile("Unsupported Disease"),
            "food_logs": common_logs,
        }
    )
    no_eligible = base_profile()
    no_eligible["allergies"] = ["milk"]
    fixtures.append(
        {
            "fixture_id": "fixture-12",
            "profile": no_eligible,
            "food_logs": common_logs,
            "catalogue_override": [
                {
                    "food_id": "TEST:MILK",
                    "food_name": "Milk food",
                    "aliases": "[]",
                    "nutrition_basis": "per_100g",
                    "allergen_status": "ESTABLISHED",
                    "allergens": "milk",
                    "research_eligibility": "ELIGIBLE_RESEARCH",
                    "source_reference": "Synthetic test fixture",
                }
            ],
        }
    )
    fixtures.append(
        {
            "fixture_id": "fixture-13",
            "profile": base_profile(),
            "food_logs": [],
        }
    )
    fixtures.append(
        {
            "fixture_id": "fixture-14",
            "profile": base_profile("Anemia"),
            "food_logs": common_logs,
        }
    )
    return fixtures


def run_fixture(fixture, catalogue):
    profile = fixture["profile"]
    food_logs = fixture["food_logs"]
    selected_catalogue = fixture.get("catalogue_override", catalogue)
    recommendation = recommend_foods(
        profile,
        food_logs,
        selected_catalogue,
    )
    daily = generate_daily_meal_plan(
        profile,
        food_logs,
        selected_catalogue,
    )
    weekly = generate_weekly_meal_plan(
        profile,
        food_logs,
        selected_catalogue,
    )
    explanation = explain_complete(
        profile,
        recommendation,
    )
    return {
        "fixture_id": fixture["fixture_id"],
        "recommendation_status": recommendation["status"],
        "daily_plan_status": daily["status"],
        "weekly_plan_status": weekly["status"],
        "current_food_review_required": recommendation[
            "current_food_analysis"
        ]["review_required"],
        "recommendation_count": len(
            recommendation["recommendations"]
        ),
        "blocked_candidate_count": len(
            recommendation["blocked_candidates"]
        ),
        "disease_explanation_status": (
            explanation["disease_explanations"][0]["status"]
            if explanation["disease_explanations"]
            else "NO_DISEASE"
        ),
    }


def main():
    catalogue = build_catalogue()
    fixtures = build_fixtures()
    write_json("synthetic_test_fixtures.json", fixtures)

    results = [
        run_fixture(fixture, catalogue)
        for fixture in fixtures
    ]
    write_json(
        "end_to_end_test_results.json",
        {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "fixture_count": len(fixtures),
            "results": results,
            "clinical_use_allowed": False,
        },
    )

    first = fixtures[0]
    profile = first["profile"]
    food_logs = first["food_logs"]
    recommendation = recommend_foods(
        profile,
        food_logs,
        catalogue,
    )
    daily = generate_daily_meal_plan(
        profile,
        food_logs,
        catalogue,
    )
    weekly = generate_weekly_meal_plan(
        profile,
        food_logs,
        catalogue,
    )
    explanation = explain_complete(profile, recommendation)
    complete = {
        "status": "PARTIAL_RESEARCH_RESULT",
        "mode": "RESEARCH_ONLY",
        "patient_profile": profile,
        "current_food_analysis": recommendation[
            "current_food_analysis"
        ],
        "recommendations": recommendation,
        "daily_meal_plan": daily,
        "weekly_meal_plan": weekly,
        "explanation": explanation,
        "clinical_use_allowed": False,
    }
    write_json("complete_analysis_response.json", complete)
    write_json("food_recommendation_response.json", recommendation)
    write_json("meal_plan_response.json", daily)
    write_json(
        "disease_explanation_response.json",
        explain_disease("Type 2 Diabetes"),
    )
    write_json(
        "chatbot_response.json",
        chatbot_response("What is type 2 diabetes?"),
    )
    write_json(
        "blocked_response_examples.json",
        {
            "no_eligible": run_fixture(fixtures[11], catalogue),
            "unsupported_disease": run_fixture(fixtures[10], catalogue),
            "missing_quantity": run_fixture(fixtures[8], catalogue),
        },
    )
    print(f"End-to-end synthetic fixtures executed: {len(fixtures)}")


if __name__ == "__main__":
    main()
