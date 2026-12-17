
import json
import re
import hashlib
from pathlib import Path
from datetime import datetime, timezone

BASE_DIR = Path(__file__).resolve().parents[1]

REPORT_DIR = (
    BASE_DIR
    / "reports"
    / "deployment"
    / "model_validation"
)

SOURCE_DIR = BASE_DIR / "src"


def load_json(filename):
    with open(
        REPORT_DIR / filename,
        encoding="utf-8"
    ) as file:
        return json.load(file)


def save_json(filename, data):
    with open(
        REPORT_DIR / filename,
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            data,
            file,
            indent=4,
            ensure_ascii=False
        )

    print(f"Updated: {filename}")


def require(condition, message):
    if not condition:
        raise ValueError(message)


print("=" * 65)
print("NUTRICARE AI - STEP 49B")
print("FINAL OUTPUT LABEL VERIFICATION")
print("=" * 65)

source_path = (
    SOURCE_DIR / "09_prepare_interactions.py"
)

source = source_path.read_text(
    encoding="utf-8-sig"
)

patterns = {
    "original_target": r'chunk\["final_ordered"\]',
    "true_mapping": r'["\']true["\']\s*:\s*1',
    "false_mapping": r'["\']false["\']\s*:\s*0',
    "ordered_count": (
        r'"ordered_count"\s*:\s*'
        r'target_counts\.get\(1,\s*0\)'
    ),
    "not_ordered_count": (
        r'"not_ordered_count"\s*:\s*'
        r'target_counts\.get\(0,\s*0\)'
    )
}

evidence = {}

for name, pattern in patterns.items():

    match = re.search(pattern, source)

    require(
        match is not None,
        f"Missing source evidence: {name}"
    )

    evidence[name] = {
        "status": "PASS",
        "line": source.count(
            "\n", 0, match.start()
        ) + 1,
        "code": match.group()
    }

    print(f"{name}: PASS")


food = load_json("food_output_labels.json")

compliance = load_json(
    "compliance_output_definition.json"
)

health = load_json(
    "health_output_labels.json"
)

combined = load_json(
    "output_label_mapping.json"
)

summary = load_json(
    "output_verification_summary.json"
)

require(
    food["output_definition"]["output_classes"]
    == [0, 1],
    "Food fitted class mismatch"
)

require(
    food["output_definition"]["class_identifiers_verified"]
    is True,
    "Food class identifiers not verified"
)

require(
    not food.get("missing_source_files"),
    "Food source files missing"
)

require(
    compliance["status"] == "SUCCESS",
    "Compliance verification incomplete"
)

require(
    health["status"] == "SUCCESS",
    "Health verification incomplete"
)

# Verify that the reviewed source matches Step 49.

source_hash = hashlib.sha256(
    source_path.read_bytes()
).hexdigest()

previous_evidence = [
    item
    for item in food["source_code_evidence"]
    if Path(item["file"]).name
    == "09_prepare_interactions.py"
]

require(
    len(previous_evidence) == 1,
    "Previous source evidence unavailable"
)

require(
    previous_evidence[0]["sha256"] == source_hash,
    "Source changed since Step 49"
)

# Verify model files have not changed.

for report in [food, compliance, health]:

    model_path = BASE_DIR / report["model_file"]

    actual_hash = hashlib.sha256(
        model_path.read_bytes()
    ).hexdigest()

    require(
        actual_hash == report["model_sha256"],
        f"Model file changed: {model_path}"
    )

    print(
        f"{report['model_name']} integrity: PASS"
    )


now = datetime.now(timezone.utc).isoformat()

definition = food["output_definition"]

definition.update({
    "class_mapping": {
        "0": "not_ordered",
        "1": "ordered"
    },
    "class_mapping_status": "VERIFIED_FROM_SOURCE",
    "class_mapping_verified": True,
    "positive_class": 1,
    "negative_class": 0,
    "ranking_score_definition": (
        "Model probability assigned to class 1 "
        "(ordered)."
    ),
    "verification_status": "SUCCESS"
})

food.update({
    "status": "SUCCESS",
    "finalized_at": now,
    "food_binary_semantics_review_completed": True,
    "binary_label_source_evidence": {
        "file": "src/09_prepare_interactions.py",
        "sha256": source_hash,
        "checks": evidence
    }
})

combined["models"]["food_recommendation"] = (
    definition
)

combined["status"] = "SUCCESS"
combined["finalized_at"] = now

summary["models_passed"] = 3
summary["models_requiring_review"] = 0
summary["models_failed"] = 0

summary["model_results"][
    "food_recommendation"
]["status"] = "SUCCESS"

summary["output_verification_status"] = "SUCCESS"

summary["food_binary_semantics_review"] = (
    "VERIFIED"
)

summary["finalized_at"] = now

summary["remaining_limitations"] = [
    "Food probabilities are not calibrated.",
    "Health probabilities are not calibrated.",
    "Health improving class has only 42 training rows.",
    "Health target leakage audit is pending.",
    "Historical feature formulas are pending.",
    "Actual API response verification is pending.",
    "Clinical validation is pending."
]

summary["clinical_use_allowed"] = False

save_json("food_output_labels.json", food)

save_json(
    "output_label_mapping.json",
    combined
)

save_json(
    "output_verification_summary.json",
    summary
)

print("\n" + "=" * 65)
print("FINAL OUTPUT VERIFICATION SUMMARY")
print("=" * 65)

print("Models passed: 3")
print("Models requiring review: 0")
print("Models failed: 0")
print("Food class mapping: VERIFIED")
print("Compliance output definition: VERIFIED")
print("Health class mapping: VERIFIED")
print("Model retraining: False")
print("Clinical use allowed: False")

print("\nSTEP 49 COMPLETED SUCCESSFULLY")
print("NEXT STEP: HEALTH TARGET LEAKAGE AUDIT")
print("=" * 65)
