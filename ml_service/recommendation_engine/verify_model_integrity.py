import hashlib
import json

from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "recommendation"
REPORT_DIR.mkdir(parents=True, exist_ok=True)


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path):
    with path.open("r", encoding="utf-8-sig") as file:
        return json.load(file)


def main():
    expected = {
        "model1_food": load_json(
            ROOT
            / "reports"
            / "deployment"
            / "model_validation"
            / "food_output_labels.json"
        ),
        "model2_compliance": load_json(
            ROOT
            / "reports"
            / "deployment"
            / "model_validation"
            / "compliance_output_definition.json"
        ),
        "model3_health": load_json(
            ROOT
            / "reports"
            / "deployment"
            / "model_validation"
            / "health_output_labels.json"
        ),
    }
    paths = {
        "model1_food": (
            ROOT
            / "deployment"
            / "models"
            / "model1_food"
            / "food_recommendation_model.joblib"
        ),
        "model2_compliance": (
            ROOT
            / "deployment"
            / "models"
            / "model2_compliance"
            / "dietary_compliance_model.joblib"
        ),
        "model3_health": (
            ROOT
            / "deployment"
            / "models"
            / "model3_health"
            / "health_trend_model.joblib"
        ),
    }

    results = {}
    all_match = True
    for model_id, path in paths.items():
        current = sha256_file(path)
        expected_hash = expected[model_id]["model_sha256"]
        matches = current == expected_hash
        all_match = all_match and matches
        results[model_id] = {
            "path": str(path.relative_to(ROOT)),
            "expected_sha256": expected_hash,
            "current_sha256": current,
            "matches_expected": matches,
        }

    report = {
        "project": "NutriCare AI",
        "step": "Model Artifact Integrity",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "models": results,
        "status": "PASS" if all_match else "FAILED",
        "model_retraining": False,
        "model_artifacts_modified": False,
    }
    (REPORT_DIR / "model_integrity_verification.json").write_text(
        json.dumps(report, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"Model integrity status: {report['status']}")


if __name__ == "__main__":
    main()
