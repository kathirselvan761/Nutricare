import asyncio
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "deployment"))

from security import ResearchSecurityMiddleware


async def _dummy_app(scope, receive, send):
    await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"application/json")]})
    await send({"type": "http.response.body", "body": b"{}"})


class SecurityMiddlewareRegressionTests(unittest.TestCase):
    def test_oversized_content_length_drains_and_sets_connection_close(self):
        app = ResearchSecurityMiddleware(_dummy_app, research_enabled=False)
        messages = []
        chunks = [b"a" * 35000, b"b" * 35001]
        drained_all = False

        async def receive():
            nonlocal drained_all
            if chunks:
                data = chunks.pop(0)
                has_more = bool(chunks)
                if not has_more:
                    drained_all = True
                return {"type": "http.request", "body": data, "more_body": has_more}
            return {"type": "http.disconnect"}

        async def send(msg):
            messages.append(msg)

        scope = {
            "type": "http",
            "method": "POST",
            "path": "/predict/food",
            "headers": [(b"content-length", b"70001")],
        }
        asyncio.run(app(scope, receive, send))
        start = next(m for m in messages if m["type"] == "http.response.start")
        body = next(m for m in messages if m["type"] == "http.response.body")
        headers = {k.lower(): v.lower() for k, v in start["headers"]}
        self.assertEqual(start["status"], 413)
        self.assertEqual(headers.get(b"connection"), b"close")
        self.assertTrue(drained_all)
        self.assertEqual(json.loads(body["body"]), {"detail": "Request body too large"})


if __name__ == "__main__":
    unittest.main()
