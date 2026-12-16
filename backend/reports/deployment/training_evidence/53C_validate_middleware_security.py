
import asyncio
import json
import secrets
import sys

from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "deployment"))

from security import ResearchSecurityMiddleware

KEY = secrets.token_urlsafe(48)

RESULTS = []

SECURITY_HEADERS = {
    b"x-content-type-options": b"nosniff",
    b"x-frame-options": b"DENY",
    b"referrer-policy": b"no-referrer",
    b"cache-control": b"no-store",
}


def check(name, condition):
    passed = bool(condition)

    RESULTS.append({
        "test": name,
        "passed": passed,
    })

    print(f"{name}: {'PASS' if passed else 'FAIL'}")


async def dummy_app(scope, receive, send):

    if scope["method"] == "POST":
        await receive()

    await send({
        "type": "http.response.start",
        "status": 200,
        "headers": [
            (b"content-type", b"application/json"),
            (b"cache-control", b"public"),
        ],
    })

    await send({
        "type": "http.response.body",
        "body": b'{"status":"OK"}',
    })


def middleware(**kwargs):

    config = {
        "research_enabled": True,
        "api_key": KEY,
    }

    config.update(kwargs)

    return ResearchSecurityMiddleware(
        dummy_app,
        **config,
    )


async def request(
    app,
    path="/predict/food",
    method="POST",
    authenticated=True,
    invalid_key=False,
    headers=None,
    chunks=None,
    delay=0,
    gate=None,
    entered=None,
):

    request_headers = list(headers or [])

    if authenticated:
        token = "invalid-key" if invalid_key else KEY

        request_headers.append((
            b"authorization",
            f"Bearer {token}".encode(),
        ))

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "headers": request_headers,
        "client": ("127.0.0.1", 12345),
        "server": ("127.0.0.1", 8001),
    }

    messages = []
    pending = list(chunks if chunks is not None else [b"{}"])

    async def receive():

        if entered is not None:
            entered.set()

        if gate is not None:
            await gate.wait()

        if delay:
            await asyncio.sleep(delay)

        if pending:
            chunk = pending.pop(0)

            return {
                "type": "http.request",
                "body": chunk,
                "more_body": bool(pending),
            }

        return {"type": "http.disconnect"}

    async def send(message):
        messages.append(message)

    await app(scope, receive, send)

    start = next(
        (
            message for message in messages
            if message["type"] == "http.response.start"
        ),
        {},
    )

    return start.get("status"), start.get("headers", [])


async def run_tests():

    print("=" * 65)
    print("NUTRICARE AI - STEP 53C")
    print("ADDITIONAL MIDDLEWARE SECURITY VALIDATION")
    print("=" * 65)

    # 1. Authentication

    app = middleware()

    status, _ = await request(
        app, authenticated=False
    )

    check("Missing API key rejected", status == 401)

    status, _ = await request(
        app, invalid_key=True
    )

    check("Invalid API key rejected", status == 401)

    # 2. Unauthorized requests must not consume quota

    app = middleware()

    statuses = []

    for _ in range(35):

        status, _ = await request(
            app, authenticated=False
        )

        statuses.append(status)

    check(
        "35 unauthorized requests rejected",
        all(status == 401 for status in statuses),
    )

    check(
        "Unauthorized requests consume no quota",
        len(app.request_times) == 0,
    )

    status, _ = await request(app)

    check(
        "Authorized request after unauthorized requests",
        status == 200,
    )

    # 3. Request size validation

    app = middleware()

    status, _ = await request(
        app,
        headers=[
            (b"content-length", b"65537"),
        ],
    )

    check("Declared oversized body rejected", status == 413)

    status, _ = await request(
        app,
        chunks=[
            b"x" * 32768,
            b"x" * 32769,
        ],
    )

    check("Streamed oversized body rejected", status == 413)

    status, _ = await request(
        app,
        chunks=[b"x" * 65536],
    )

    check("Exact body size boundary accepted", status == 200)

    status, _ = await request(
        app,
        headers=[
            (b"content-length", b"-1"),
        ],
    )

    check("Invalid Content-Length rejected", status == 400)

    status, _ = await request(
        app,
        headers=[
            (b"content-length", b"2"),
            (b"content-length", b"2"),
        ],
    )

    check("Duplicate Content-Length rejected", status == 400)

    check("Size rejection releases active slot", app.active == 0)

    # 4. Request body timeout

    app = middleware(body_timeout=0.2)

    status, _ = await request(
        app,
        delay=0.5,
    )

    check("Slow request body rejected", status == 408)

    check("Timeout releases active slot", app.active == 0)

    status, _ = await request(
        app,
        chunks=[b"a", b"b", b"c"],
        delay=0.09,
    )

    check("Total streamed body deadline enforced", status == 408)

    status, _ = await request(app)

    check("Request accepted after timeout", status == 200)

    # 5. Concurrency protection

    app = middleware()

    gate = asyncio.Event()

    entered = [
        asyncio.Event() for _ in range(4)
    ]

    tasks = [
        asyncio.create_task(
            request(
                app,
                gate=gate,
                entered=event,
            )
        )
        for event in entered
    ]

    try:

        await asyncio.wait_for(
            asyncio.gather(
                *(event.wait() for event in entered)
            ),
            timeout=3,
        )

        check(
            "Four concurrent requests admitted",
            app.active == 4,
        )

        status, headers = await request(app)

        check("Fifth concurrent request rejected", status == 429)

        check(
            "Concurrency Retry-After present",
            b"retry-after" in dict(headers),
        )

        status, _ = await request(
            app,
            path="/health",
            method="GET",
            authenticated=False,
        )

        check(
            "Health path bypasses prediction concurrency limit",
            status == 200,
        )

    finally:

        gate.set()

        completed = await asyncio.gather(*tasks)

    check(
        "Four concurrent requests completed",
        all(status == 200 for status, _ in completed),
    )

    check("Concurrency slots released", app.active == 0)

    status, _ = await request(app)

    check("Request accepted after slot release", status == 200)

    # 6. Rate limiting

    app = middleware()

    statuses = []

    for _ in range(30):

        status, _ = await request(app)

        statuses.append(status)

    check(
        "First 30 authorized requests accepted",
        all(status == 200 for status in statuses),
    )

    status, headers = await request(app)

    check("31st request rate limited", status == 429)

    check(
        "Rate limit Retry-After correct",
        dict(headers).get(b"retry-after") == b"60",
    )

    status, _ = await request(
        app,
        path="/health",
        method="GET",
        authenticated=False,
    )

    check(
        "Health path bypasses prediction rate limit",
        status == 200,
    )

    # Short window for expiry testing

    app = middleware(
        rate_limit_requests=1,
        rate_limit_window=0.2,
    )

    await request(app)

    status, _ = await request(app)

    check("Short-window rate limit enforced", status == 429)

    await asyncio.sleep(0.3)

    status, _ = await request(app)

    check("Rate limit expires correctly", status == 200)

    # 7. Disabled mode

    app = middleware(research_enabled=False)

    status, _ = await request(
        app, authenticated=False
    )

    check("Disabled mode rejects missing key", status == 403)

    status, _ = await request(app)

    check("Disabled mode rejects valid key", status == 403)

    # 8. Response security headers

    app = middleware()

    status, headers = await request(app)

    for name, expected in SECURITY_HEADERS.items():

        values = [
            value for key, value in headers
            if key.lower() == name
        ]

        check(
            f"Header {name.decode()} correct and unique",
            values == [expected],
        )

    status, headers = await request(
        app, authenticated=False
    )

    check(
        "Rejected response contains security headers",
        all(
            dict(headers).get(name) == expected
            for name, expected in SECURITY_HEADERS.items()
        ),
    )


async def main():

    try:
        await run_tests()

    except Exception as exc:
        check(
            f"Unexpected test exception: {type(exc).__name__}",
            False,
        )

    passed = sum(
        result["passed"] for result in RESULTS
    )

    failed = len(RESULTS) - passed

    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "scope": "Isolated ASGI middleware tests",
        "uses_real_patient_data": False,
        "uses_trained_model_predictions": False,
        "total_checks": len(RESULTS),
        "passed": passed,
        "failed": failed,
        "clinical_use_allowed": False,
        "results": RESULTS,
    }

    output = (
        ROOT
        / "reports"
        / "deployment"
        / "integration"
        / "middleware_security_validation.json"
    )

    output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    output.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("\n" + "=" * 65)
    print("FINAL MIDDLEWARE SECURITY SUMMARY")
    print("=" * 65)

    print("Total checks:", len(RESULTS))
    print("Passed:", passed)
    print("Failed:", failed)
    print("Clinical use allowed: False")

    print(
        "STEP 53C STATUS:",
        "PASS" if failed == 0 else "FAILED",
    )

    print("Saved:", output)

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
