
# ============================================================
# NUTRICARE AI - STEP 53
# AUTOMATED RESEARCH API SECURITY VALIDATION
# ============================================================

import argparse
import copy
import getpass
import hashlib
import json
import math
import os

from pathlib import Path
from datetime import datetime, timezone

from urllib.request import (
    Request,
    build_opener,
    HTTPRedirectHandler,
    ProxyHandler,
)

from urllib.error import HTTPError


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[1]

BASE_URL = "http://127.0.0.1:8001"

REPORT_DIR = (
    BASE_DIR
    / "reports"
    / "deployment"
    / "integration"
)

FIXTURE_PATH = (
    BASE_DIR
    / "reports"
    / "deployment"
    / "combined_test_request.json"
)

REPORT_DIR.mkdir(parents=True, exist_ok=True)

RESULTS = []

EXPECTED_MODELS = {
    "food": ("food_recommendation", 28),
    "compliance": ("dietary_compliance", 8),
    "health": ("health_trend", 14),
}

EXPECTED_HEADERS = {
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "no-referrer",
    "cache-control": "no-store",
}


# ============================================================
# HTTP CLIENT - LOCAL ONLY
# ============================================================

class NoRedirect(HTTPRedirectHandler):

    def redirect_request(
        self, req, fp, code, msg, headers, newurl
    ):

        return None


OPENER = build_opener(
    ProxyHandler({}),
    NoRedirect(),
)


def request(
    endpoint,
    method="GET",
    payload=None,
    token=None,
):

    headers = {
        "Accept": "application/json",
    }

    data = None

    if payload is not None:

        headers["Content-Type"] = (
            "application/json"
        )

        data = json.dumps(
            payload,
            allow_nan=False,
        ).encode("utf-8")

    if token is not None:

        headers["Authorization"] = (
            f"Bearer {token}"
        )

    req = Request(
        BASE_URL + endpoint,
        data=data,
        headers=headers,
        method=method,
    )

    try:

        with OPENER.open(
            req,
            timeout=60,
        ) as response:

            status = response.status
            response_headers = dict(
                response.headers.items()
            )
            raw = response.read()

    except HTTPError as error:

        status = error.code
        response_headers = dict(
            error.headers.items()
        )
        raw = error.read()

    try:

        body = json.loads(raw)

    except (ValueError, UnicodeError):

        body = {}

    return {
        "http_status": status,
        "headers": {
            key.lower(): value
            for key, value
            in response_headers.items()
        },
        "body": body,
    }


# ============================================================
# REPORT UTILITIES
# ============================================================

def timestamp():

    return datetime.now(
        timezone.utc
    ).isoformat()


def check(name, condition, details=None):

    status = "PASS" if condition else "FAIL"

    RESULTS.append({
        "test": name,
        "status": status,
        "details": details,
    })

    print(f"{name}: {status}")

    if details is not None:

        print("  Details:", details)

    return condition


def save_json(filename, data):

    path = REPORT_DIR / filename

    with open(
        path,
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            data,
            file,
            indent=4,
            allow_nan=False,
        )

    print("Saved:", path)


def sha256(path):

    digest = hashlib.sha256()

    with open(path, "rb") as file:

        for chunk in iter(
            lambda: file.read(1024 * 1024),
            b"",
        ):

            digest.update(chunk)

    return digest.hexdigest()


# ============================================================
# MODEL FILE INTEGRITY
# ============================================================

def verify_model_integrity():

    print("\nMODEL FILE INTEGRITY")

    source = (
        BASE_DIR / "models" / "optimized"
    )

    destination = (
        BASE_DIR / "deployment" / "models"
    )

    expected_files = [
        "model1_food/food_recommendation_model.joblib",
        "model1_food/model_metadata.json",
        "model2_compliance/dietary_compliance_model.joblib",
        "model2_compliance/model_metadata.json",
        "model3_health/health_trend_model.joblib",
        "model3_health/model_metadata.json",
    ]

    records = []

    for relative in expected_files:

        original = source / relative

        deployed = destination / relative

        original_hash = (
            sha256(original)
            if original.is_file()
            else None
        )

        deployed_hash = (
            sha256(deployed)
            if deployed.is_file()
            else None
        )

        passed = (
            original_hash is not None
            and original_hash == deployed_hash
        )

        check(
            f"Integrity: {relative}",
            passed,
        )

        records.append({
            "file": relative,
            "optimized_sha256": original_hash,
            "deployment_sha256": deployed_hash,
            "status": (
                "PASS" if passed else "FAIL"
            ),
        })

    return records


# ============================================================
# LOAD SYNTHETIC FIXTURES
# ============================================================

def load_fixtures():

    with open(
        FIXTURE_PATH,
        encoding="utf-8",
    ) as file:

        combined = json.load(file)

    if combined.get("synthetic_data") is not True:

        raise ValueError(
            "Synthetic fixture required"
        )

    fixtures = {}

    for name, (_, count) in (
        EXPECTED_MODELS.items()
    ):

        features = combined.get(name)

        if (
            not isinstance(features, dict)
            or len(features) != count
        ):

            raise ValueError(
                f"Invalid fixture: {name}"
            )

        fixtures[name] = {
            "synthetic_data": True,
            "features": features,
        }

    fixtures["all"] = combined

    return fixtures


# ============================================================
# PUBLIC API VERIFICATION
# ============================================================

def verify_public_api(mode):

    print("\nPUBLIC API VERIFICATION")

    root = request("/")
    health = request("/health")
    safety = request("/safety")
    models = request("/models")

    for name, response in [
        ("Root", root),
        ("Health", health),
        ("Safety", safety),
        ("Models", models),
    ]:

        check(
            f"{name}: HTTP 200",
            response["http_status"] == 200,
        )

    check(
        "API version 1.2.0",
        root["body"].get("version") == "1.2.0",
    )

    check(
        "API running",
        root["body"].get("status") == "RUNNING",
    )

    check(
        "Three models loaded",
        health["body"].get("loaded_models") == 3
        and health["body"].get("total_models") == 3
        and health["body"].get("failed_models") == 0,
    )

    check(
        "Health status",
        health["body"].get("status") == "healthy",
    )

    check(
        "Total model input features",
        models["body"].get(
            "total_input_features"
        ) == 50,
    )

    body = safety["body"]

    check(
        "Research-only mode",
        body.get("mode") == "RESEARCH_ONLY",
    )

    check(
        "Clinical deployment not approved",
        body.get("clinical_deployment")
        == "NOT APPROVED",
    )

    for flag in [
        "clinical_use_allowed",
        "patient_predictions_enabled",
        "patient_consumption_allowed",
    ]:

        check(
            f"{flag} disabled",
            body.get(flag) is False,
        )

    check(
        "Authentication required",
        body.get(
            "research_authentication_required"
        ) is True,
    )

    expected_enabled = mode == "enabled"

    check(
        "Expected research configuration",
        body.get(
            "research_predictions_enabled"
        ) is expected_enabled
        and root["body"].get(
            "research_predictions_enabled"
        ) is expected_enabled,
    )

    print("\nSECURITY RESPONSE HEADERS")

    for key, expected in EXPECTED_HEADERS.items():

        check(
            key,
            health["headers"].get(key)
            == expected,
        )

    return body


# ============================================================
# POST RESPONSE TEST
# ============================================================

def test_post(
    name,
    endpoint,
    payload,
    expected_status,
    token=None,
    expected_detail=None,
):

    result = request(
        endpoint,
        method="POST",
        payload=payload,
        token=token,
    )

    passed = (
        result["http_status"]
        == expected_status
    )

    if expected_detail is not None:

        passed = (
            passed
            and result["body"].get("detail")
            == expected_detail
        )

    check(
        name,
        passed,
        {
            "expected": expected_status,
            "actual": result["http_status"],
        },
    )

    return result


# ============================================================
# REQUEST SIZE PROTECTION
# ============================================================

def test_request_size():

    print("\nREQUEST SIZE PROTECTION")

    payload = {
        "synthetic_data": True,
        "features": {
            "test": "x" * 70000
        },
    }

    result = test_post(
        "Oversized request rejected",
        "/predict/food",
        payload,
        413,
        expected_detail="Request body too large",
    )

    check(
        "Oversized response security headers",
        all(
            result["headers"].get(key) == value
            for key, value
            in EXPECTED_HEADERS.items()
        ),
    )


# ============================================================
# DISABLED MODE TESTS
# ============================================================

def test_disabled(fixtures):

    print("\nDISABLED MODE VERIFICATION")

    for name, payload in fixtures.items():

        test_post(
            f"{name}: disabled protection",
            f"/predict/{name}",
            payload,
            403,
            expected_detail=(
                "Research predictions are disabled"
            ),
        )


# ============================================================
# RATE LIMIT VERIFICATION
# ============================================================

def test_rate_limit(fixtures):

    print("\nLOCAL RATE LIMIT VERIFICATION")

    statuses = []

    # Bounded local-only test.
    # No authenticated predictions are performed.

    for _ in range(35):

        result = request(
            "/predict/food",
            method="POST",
            payload=fixtures["food"],
        )

        status = result["http_status"]

        statuses.append(status)

        if status == 429:

            check(
                "Rate limit HTTP 429",
                True,
                len(statuses),
            )

            retry_after = result[
                "headers"
            ].get("retry-after", "")

            check(
                "Retry-After header",
                retry_after.isdigit()
                and int(retry_after) > 0,
            )

            break

    else:

        check(
            "Rate limit HTTP 429",
            False,
            statuses,
        )

    check(
        "Only expected rejection statuses",
        all(
            status in (403, 429)
            for status in statuses
        ),
    )

    health = request("/health")

    check(
        "Health endpoint remains available",
        health["http_status"] == 200,
    )


# ============================================================
# PREDICTION RESPONSE VALIDATION
# ============================================================

def validate_prediction(name, body):

    model_name, feature_count = (
        EXPECTED_MODELS[name]
    )

    check(
        f"{name}: response contract",
        body.get("status") == "SUCCESS"
        and body.get("model") == model_name
        and body.get("input_feature_count")
        == feature_count
        and body.get("mode") == "RESEARCH_ONLY"
        and isinstance(
            body.get("interpretation"), str
        ),
    )

    check(
        f"{name}: safety flags",
        body.get("clinical_use_allowed") is False
        and body.get(
            "patient_consumption_allowed"
        ) is False,
    )

    prediction = body.get("prediction")

    if name == "compliance":

        check(
            "Compliance output within 0-1",
            type(prediction) in (int, float)
            and math.isfinite(prediction)
            and 0 <= prediction <= 1,
        )

        check(
            "Compliance has no class probabilities",
            "class_probabilities" not in body,
        )

        return

    classes = (
        [0, 1]
        if name == "food"
        else [0, 1, 2]
    )

    check(
        f"{name}: valid output class",
        type(prediction) is int
        and prediction in classes,
    )

    probabilities = body.get(
        "class_probabilities"
    )

    valid = (
        isinstance(probabilities, dict)
        and set(probabilities)
        == {str(label) for label in classes}
        and all(
            type(value) in (int, float)
            and math.isfinite(value)
            and 0 <= value <= 1
            for value in probabilities.values()
        )
    )

    check(
        f"{name}: valid probabilities",
        valid,
    )

    check(
        f"{name}: probability sum",
        valid and math.isclose(
            sum(probabilities.values()),
            1.0,
            abs_tol=1e-5,
        ),
    )


# ============================================================
# ENABLED MODE - AUTHENTICATION
# ============================================================

def test_enabled(fixtures, token):

    print("\nAUTHENTICATION TESTS")

    test_post(
        "Missing API key rejected",
        "/predict/food",
        fixtures["food"],
        401,
        expected_detail=(
            "Research API key required"
        ),
    )

    test_post(
        "Invalid API key rejected",
        "/predict/food",
        fixtures["food"],
        401,
        token="invalid-local-test-key",
        expected_detail=(
            "Invalid research API key"
        ),
    )

    print("\nSYNTHETIC FLAG VALIDATION")

    for value, status in [
        (False, 403),
        ("true", 422),
        (1, 422),
    ]:

        payload = copy.deepcopy(
            fixtures["food"]
        )

        payload["synthetic_data"] = value

        test_post(
            f"Single request flag {value!r}",
            "/predict/food",
            payload,
            status,
            token,
        )

    payload = copy.deepcopy(
        fixtures["all"]
    )

    payload["synthetic_data"] = "true"

    test_post(
        "Combined strict Boolean validation",
        "/predict/all",
        payload,
        422,
        token,
    )

    print("\nSUCCESSFUL SYNTHETIC PREDICTIONS")

    for name, payload in fixtures.items():

        result = test_post(
            f"{name}: successful prediction",
            f"/predict/{name}",
            payload,
            200,
            token,
        )

        if result["http_status"] != 200:

            continue

        body = result["body"]

        if name != "all":

            validate_prediction(name, body)

        else:

            check(
                "Combined response safety",
                body.get("status") == "SUCCESS"
                and body.get("mode")
                == "RESEARCH_ONLY"
                and body.get(
                    "clinical_use_allowed"
                ) is False
                and body.get(
                    "patient_consumption_allowed"
                ) is False,
            )

            for model, (key, _) in (
                EXPECTED_MODELS.items()
            ):

                validate_prediction(
                    model,
                    body.get(key, {}),
                )

    print("\nFEATURE VALIDATION TESTS")

    invalid_cases = [
        ("food", "age", -10),
        ("food", "age", "35"),
        ("food", "age", True),
        ("food", "age", None),
        ("food", "gender", "__invalid__"),
        ("food", "has_type2_diabetes", 2),
        ("food", "hour_sin", 1.5),
        ("compliance", "health_compliance_rate", 1.5),
        ("compliance", "month", 13),
        ("compliance", "week_of_year", 54),
        ("health", "quarter", 5),
        ("health", "compliance_rate", -0.1),
    ]

    for model, feature, value in invalid_cases:

        payload = copy.deepcopy(
            fixtures[model]
        )

        payload["features"][feature] = value

        test_post(
            f"Invalid {feature}={value!r}",
            f"/predict/{model}",
            payload,
            422,
            token,
        )

    payload = copy.deepcopy(
        fixtures["food"]
    )

    payload["features"].pop("age")

    test_post(
        "Missing feature rejected",
        "/predict/food",
        payload,
        422,
        token,
    )

    payload = copy.deepcopy(
        fixtures["food"]
    )

    payload["features"]["unexpected_field"] = 1

    test_post(
        "Extra feature rejected",
        "/predict/food",
        payload,
        422,
        token,
    )

    print("\nFITTED IMPUTER RUNTIME TESTS")

    nullable_cases = [
        ("food", "has_type2_diabetes"),
        ("compliance", "previous_week_compliance"),
        ("health", "previous_quarter_bmi"),
    ]

    for model, feature in nullable_cases:

        payload = copy.deepcopy(
            fixtures[model]
        )

        payload["features"][feature] = None

        result = test_post(
            f"Supported null: {feature}",
            f"/predict/{model}",
            payload,
            200,
            token,
        )

        if result["http_status"] == 200:

            validate_prediction(
                model,
                result["body"],
            )


# ============================================================
# MAIN EXECUTION
# ============================================================

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--mode",
        choices=["disabled", "enabled"],
        required=True,
    )

    args = parser.parse_args()

    mode = args.mode

    print("=" * 65)
    print("NUTRICARE AI - STEP 53")
    print("RESEARCH API SECURITY VALIDATION")
    print("=" * 65)

    print("API:", BASE_URL)
    print("Test mode:", mode)

    execution_error = None
    before = []
    after = []
    safety = {}

    try:

        before = verify_model_integrity()

        safety = verify_public_api(mode)

        if any(
            result["status"] == "FAIL"
            for result in RESULTS
        ):

            raise RuntimeError(
                "Preflight verification failed"
            )

        confirmation = input(
            "\nConfirm existing fixtures contain "
            "synthetic data only [yes/no]: "
        ).strip().lower()

        if confirmation != "yes":

            raise RuntimeError(
                "Synthetic provenance not confirmed"
            )

        fixtures = load_fixtures()

        if mode == "disabled":

            test_disabled(fixtures)

            test_request_size()

            test_rate_limit(fixtures)

        else:

            token = os.getenv(
                "RESEARCH_API_KEY"
            )

            if not token:

                token = getpass.getpass(
                    "Local research API key: "
                )

            if len(token) < 32:

                raise ValueError(
                    "Invalid local test key"
                )

            test_enabled(
                fixtures,
                token,
            )

    except Exception as error:

        execution_error = type(error).__name__

        print(
            "Execution error:",
            execution_error,
        )

    finally:

        if before:

            after = verify_model_integrity()

            check(
                "Model artifacts unchanged",
                before == after,
            )

        passed = sum(
            item["status"] == "PASS"
            for item in RESULTS
        )

        failed = sum(
            item["status"] == "FAIL"
            for item in RESULTS
        )

        status = (
            "LOCAL_SECURITY_TESTS_PASS"
            if failed == 0
            and execution_error is None
            else "LOCAL_SECURITY_TESTS_FAILED"
        )

        summary = {
            "project": "NutriCare AI",
            "step": 53,
            "generated_at": timestamp(),
            "test_environment": "LOCAL_ONLY",
            "base_url": BASE_URL,
            "test_mode": mode,
            "status": status,
            "total_checks": len(RESULTS),
            "checks_passed": passed,
            "checks_failed": failed,
            "execution_error": execution_error,
            "observed_safety_status": safety,
            "clinical_use_allowed": False,
            "cloud_authorization_verified": False,
            "distributed_rate_limit_verified": False,
            "model_retraining": False,
            "test_results": RESULTS,
        }

        save_json(
            f"security_validation_{mode}.json",
            summary,
        )

        save_json(
            "deployment_integrity_report.json",
            {
                "before": before,
                "after": after,
                "unchanged": bool(before)
                and before == after,
                "remote_artifacts_verified": False,
            },
        )

        print("\n" + "=" * 65)
        print("FINAL SECURITY VALIDATION SUMMARY")
        print("=" * 65)

        print("Mode:", mode)
        print("Total checks:", len(RESULTS))
        print("Passed:", passed)
        print("Failed:", failed)
        print("Clinical use allowed: False")
        print("STEP 53 STATUS:", status)

        if failed or execution_error:

            raise SystemExit(1)


if __name__ == "__main__":

    main()
