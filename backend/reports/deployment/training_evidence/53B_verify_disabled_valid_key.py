
import json
import getpass

from pathlib import Path
from urllib.request import Request, build_opener
from urllib.request import ProxyHandler, HTTPRedirectHandler
from urllib.error import HTTPError
from datetime import datetime, timezone


BASE_DIR = Path(__file__).resolve().parents[1]
BASE_URL = "http://127.0.0.1:8001"

REPORT_DIR = (
    BASE_DIR / "reports" / "deployment" / "integration"
)

REPORT_DIR.mkdir(parents=True, exist_ok=True)


class NoRedirect(HTTPRedirectHandler):

    def redirect_request(self, *args, **kwargs):
        return None


opener = build_opener(
    ProxyHandler({}),
    NoRedirect()
)

print("=" * 65)
print("NUTRICARE AI - DISABLED VALID KEY VERIFICATION")
print("=" * 65)

# Verify server safety configuration

with opener.open(
    BASE_URL + "/safety",
    timeout=30
) as response:

    safety = json.load(response)

if safety.get("research_predictions_enabled") is not False:
    raise RuntimeError("Research predictions must be disabled")

if safety.get("clinical_use_allowed") is not False:
    raise RuntimeError("Clinical use must be disabled")

print("Safety configuration: PASS")

# Load synthetic fixture

fixture_path = (
    BASE_DIR
    / "reports"
    / "deployment"
    / "combined_test_request.json"
)

with open(fixture_path, encoding="utf-8") as file:
    fixture = json.load(file)

if fixture.get("synthetic_data") is not True:
    raise ValueError("Synthetic fixture required")

confirmation = input(
    "Confirm synthetic fixtures only [yes/no]: "
).strip().lower()

if confirmation != "yes":
    raise RuntimeError("Synthetic provenance not confirmed")

# Hidden key input

key = getpass.getpass(
    "Enter previously verified local API key: "
)

if len(key) < 32:
    raise ValueError("API key missing or invalid")

results = []

try:

    for model in ["food", "compliance", "health", "all"]:

        print(f"\nTesting: {model}")

        if model == "all":
            payload = fixture
        else:
            payload = {
                "synthetic_data": True,
                "features": fixture[model]
            }

        request = Request(
            BASE_URL + f"/predict/{model}",
            data=json.dumps(
                payload,
                allow_nan=False
            ).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {key}"
            },
            method="POST"
        )

        status = None
        detail = None

        try:

            with opener.open(
                request,
                timeout=30
            ) as response:

                status = response.status

        except HTTPError as error:

            status = error.code

            try:
                body = json.loads(error.read())
                detail = body.get("detail")
            except (ValueError, AttributeError):
                detail = "Error body unavailable"

        except Exception as error:

            detail = type(error).__name__

        passed = (
            status == 403
            and detail == "Research predictions are disabled"
        )

        result = {
            "model": model,
            "expected": 403,
            "actual": status,
            "expected_detail_verified": passed,
            "result": "PASS" if passed else "FAIL"
        }

        results.append(result)

        print("Expected: 403")
        print("Actual:", status)
        print("Result:", result["result"])

finally:

    del key

passed_count = sum(
    item["result"] == "PASS"
    for item in results
)

failed_count = len(results) - passed_count

summary = {
    "project": "NutriCare AI",
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "environment": "LOCAL_ONLY",
    "research_predictions_enabled": False,
    "clinical_use_allowed": False,
    "key_validity_independently_verified": False,
    "total_checks": len(results),
    "passed": passed_count,
    "failed": failed_count,
    "results": results
}

report_path = (
    REPORT_DIR / "disabled_valid_key_verification.json"
)

with open(report_path, "w", encoding="utf-8") as file:
    json.dump(summary, file, indent=4)

print("\n" + "=" * 65)
print("FINAL VERIFICATION SUMMARY")
print("=" * 65)

print("Total checks:", len(results))
print("Passed:", passed_count)
print("Failed:", failed_count)
print("Saved:", report_path)

if failed_count:
    raise SystemExit(1)

print("DISABLED STATE VERIFICATION: PASS")
