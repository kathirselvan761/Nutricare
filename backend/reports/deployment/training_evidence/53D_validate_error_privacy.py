import asyncio
import json
import os
import secrets
import sys
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "deployment"))

KEY = secrets.token_urlsafe(48)
os.environ["RESEARCH_API_KEY"] = KEY
os.environ["ENABLE_RESEARCH_PREDICTIONS"] = "true"

from main import app

MARKER = "SYNTHETIC_PRIVACY_TEST_987654"
RESULTS = []


async def request(path, payload):
    body = json.dumps(payload).encode()

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "root_path": "",
        "headers": [
            (b"content-type", b"application/json"),
            (b"authorization", f"Bearer {KEY}".encode()),
            (b"content-length", str(len(body)).encode()),
        ],
        "client": ("127.0.0.1", 12345),
        "server": ("127.0.0.1", 8001),
    }

    messages = []
    delivered = False

    async def receive():
        nonlocal delivered

        if not delivered:
            delivered = True
            return {
                "type": "http.request",
                "body": body,
                "more_body": False,
            }

        return {"type": "http.disconnect"}

    async def send(message):
        messages.append(message)

    await app(scope, receive, send)

    start = next(
        m for m in messages
        if m["type"] == "http.response.start"
    )

    response_body = b"".join(
        m.get("body", b"")
        for m in messages
        if m["type"] == "http.response.body"
    ).decode()

    return start["status"], response_body


def check(name, condition):
    passed = bool(condition)

    RESULTS.append({
        "test": name,
        "passed": passed,
    })

    print(f"{name}: {'PASS' if passed else 'FAIL'}")


async def main():
    print("=" * 65)
    print("NUTRICARE AI - STEP 53D")
    print("VALIDATION ERROR PRIVACY TEST")
    print("=" * 65)

    async with app.router.lifespan_context(app):

        cases = [
            (
                "/predict/food",
                {
                    "synthetic_data": MARKER,
                    "features": {},
                },
            ),
            (
                "/predict/compliance",
                {
                    "synthetic_data": True,
                    "features": MARKER,
                },
            ),
            (
                "/predict/health",
                {
                    "synthetic_data": True,
                    "features": {},
                    MARKER: MARKER,
                },
            ),
            (
                "/predict/all",
                {
                    "synthetic_data": MARKER,
                    "food": {},
                    "compliance": {},
                    "health": {},
                },
            ),
        ]

        for path, payload in cases:
            status, body = await request(path, payload)

            check(
                f"{path}: HTTP 422",
                status == 422,
            )

            check(
                f"{path}: submitted marker not exposed",
                MARKER not in body,
            )

            check(
                f"{path}: sanitized error response",
                json.loads(body) == {
                    "detail": "Invalid request schema"
                },
            )

            check(
                f"{path}: API key not exposed",
                KEY not in body,
            )

    passed = sum(r["passed"] for r in RESULTS)
    failed = len(RESULTS) - passed

    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "scope": "FastAPI RequestValidationError privacy",
        "synthetic_data_only": True,
        "clinical_use_allowed": False,
        "total_checks": len(RESULTS),
        "passed": passed,
        "failed": failed,
        "results": RESULTS,
    }

    output = (
        ROOT
        / "reports"
        / "deployment"
        / "integration"
        / "error_privacy_validation.json"
    )

    output.parent.mkdir(parents=True, exist_ok=True)

    output.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("\n" + "=" * 65)
    print("FINAL ERROR PRIVACY SUMMARY")
    print("=" * 65)
    print("Total checks:", len(RESULTS))
    print("Passed:", passed)
    print("Failed:", failed)
    print("Clinical use allowed: False")
    print("Saved:", output)

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    try:
        exit_code = asyncio.run(main())
    finally:
        os.environ.pop("RESEARCH_API_KEY", None)
        os.environ["ENABLE_RESEARCH_PREDICTIONS"] = "false"

    sys.exit(exit_code)
