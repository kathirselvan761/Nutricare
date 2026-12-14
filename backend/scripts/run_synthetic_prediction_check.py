"""Guarded synthetic-only ML prediction test script.

Requires:
1. Explicit CLI flag: --confirm-authorized
2. ML_RESEARCH_INFERENCE_ENABLED=true in environment
3. ML_API_KEY configured in environment (never logged)
4. Live GET /safety confirming research_predictions_enabled == True
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import config  # noqa: E402
from app.services.ai_service import fetch_ai_safety  # noqa: E402
from app.services.feature_engineering import validate_synthetic_features  # noqa: E402
from app.services.ml_client import MLClient  # noqa: E402

FIXTURES_PATH = Path(__file__).resolve().parent / "synthetic_ml_fixtures.json"


async def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run guarded synthetic-only ML prediction checks."
    )
    parser.add_argument(
        "--confirm-authorized",
        action="store_true",
        help="Explicitly confirm ML owner and research safety authorization.",
    )
    args = parser.parse_args()

    if not args.confirm_authorized:
        print("BLOCKED: Pass --confirm-authorized only after ML owner approval.")
        return 1

    if not config.ML_RESEARCH_INFERENCE_ENABLED:
        print("BLOCKED: ML_RESEARCH_INFERENCE_ENABLED is false.")
        return 1

    if not config.ML_API_KEY:
        print("BLOCKED: ML_API_KEY is not configured in environment.")
        return 1

    safety = await fetch_ai_safety(use_cache=False)
    if not safety.get("available") or not safety.get("research_predictions_enabled", False):
        print("BLOCKED: External /safety endpoint does not permit research inference.")
        return 1

    fixtures = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
    food = validate_synthetic_features(
        "food_recommendation", fixtures["food_recommendation"]["features"]
    )
    compliance = validate_synthetic_features(
        "dietary_compliance", fixtures["dietary_compliance"]["features"]
    )
    health = validate_synthetic_features(
        "health_trend", fixtures["health_trend"]["features"]
    )

    client = MLClient()
    results = {
        "food": await client.predict_food(food, synthetic_data=True),
        "compliance": await client.predict_compliance(compliance, synthetic_data=True),
        "health": await client.predict_health(health, synthetic_data=True),
        "all": await client.predict_all(
            food=food,
            compliance=compliance,
            health=health,
            synthetic_data=True,
        ),
    }
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
