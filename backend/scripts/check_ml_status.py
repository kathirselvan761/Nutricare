"""Read-only ML server status check script (GET /health, /models, /safety only)."""

import asyncio
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.ai_service import fetch_ai_health, fetch_ai_models, fetch_ai_safety  # noqa: E402


async def main() -> None:
    health, models, safety = await asyncio.gather(
        fetch_ai_health(use_cache=False),
        fetch_ai_models(use_cache=False),
        fetch_ai_safety(use_cache=False),
    )
    print("=== /health ===")
    print(json.dumps(health, indent=2))
    print("=== /models ===")
    print(json.dumps(models, indent=2))
    print("=== /safety ===")
    print(json.dumps(safety, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
