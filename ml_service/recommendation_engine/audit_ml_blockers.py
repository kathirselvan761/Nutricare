import csv
import json

from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "recommendation"
DEPLOYMENT_REPORT_DIR = ROOT / "reports" / "deployment"
REPORT_DIR.mkdir(parents=True, exist_ok=True)


def load_json(path):
    with path.open("r", encoding="utf-8-sig") as file:
        return json.load(file)


def load_csv(path):
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def main():
    formulas = load_json(
        DEPLOYMENT_REPORT_DIR
        / "feature_engineering"
        / "feature_formulas.json"
    )
    leakage = load_json(
        DEPLOYMENT_REPORT_DIR
        / "model_validation"
        / "health_leakage_audit_summary.json"
    )
    target_distribution = load_csv(
        ROOT / "reports" / "splits" / "target_distribution.csv"
    )
    evaluation = load_json(
        ROOT
        / "reports"
        / "optimized_evaluation"
        / "model3_health"
        / "evaluation_metrics.json"
    )
    classification = load_csv(
        ROOT
        / "reports"
        / "optimized_evaluation"
        / "model3_health"
        / "optimized_classification_report.csv"
    )

    feature_definitions = formulas["models"]["health_trend"]["features"]
    compliance_feature = formulas["models"]["dietary_compliance"]["features"]

    feature_status = {
        "health_compliance_rate": {
            "status": "BLOCKED_UPSTREAM_SCORE_GENERATION",
            "formula_status": compliance_feature[
                "health_compliance_rate"
            ]["verification_status"],
            "notes": compliance_feature[
                "health_compliance_rate"
            ]["notes"],
        },
        "health_trend": {
            "status": "BLOCKED_UPSTREAM_LABEL_GENERATION",
            "formula_status": feature_definitions[
                "health_trend"
            ]["verification_status"],
            "notes": feature_definitions["health_trend"]["notes"],
        },
    }
    for feature in [
        "current_bmi",
        "bmi_change",
        "condition_severity_change",
        "nutritional_gap_score",
        "compliance_rate",
        "compliance_improvement",
    ]:
        feature_status[feature] = {
            "status": "BLOCKED_UPSTREAM_FORMULA",
            "formula_status": feature_definitions[feature][
                "verification_status"
            ],
            "notes": feature_definitions[feature]["notes"],
        }

    health_training = next(
        row
        for row in target_distribution
        if row["model"] == "model3_health"
        and row["split"] == "train"
        and row["statistic"] == "improving"
    )
    class_metrics = {
        row[""]: {
            "precision": float(row["precision"]),
            "recall": float(row["recall"]),
            "f1_score": float(row["f1-score"]),
            "support": int(float(row["support"])),
        }
        for row in classification
        if row[""] in {"declining", "improving", "stable"}
    }

    report = {
        "project": "NutriCare AI",
        "step": "Existing ML Model Blocker Resolution",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "features": feature_status,
        "health_trend_evidence": {
            "training_rows": formulas["models"]["health_trend"][
                "training_rows"
            ],
            "reused_test_set": evaluation["summary"]["evaluation_type"],
            "fresh_independent_chronological_holdout": "NOT_AVAILABLE",
            "training_improving_class_records": int(
                float(health_training["value"])
            ),
            "training_improving_class_percentage": float(
                health_training["percentage"]
            ),
            "reused_test_metrics": evaluation["optimized_metrics"],
            "per_class_metrics": class_metrics,
            "probability_calibration": "NOT_ASSESSED",
            "full_leakage_clearance": leakage["full_leakage_clearance"],
            "temporal_checks": leakage["status"],
            "upstream_review_required": leakage[
                "upstream_review_required"
            ],
            "clinical_use_allowed": leakage["clinical_use_allowed"],
        },
        "model_retraining": False,
        "model_artifacts_modified": False,
        "status": "BLOCKED_UPSTREAM_EVIDENCE_REQUIRED",
        "required_actions": [
            "Obtain original score-generation documentation for health_compliance_rate.",
            "Obtain original label-generation criteria for health_trend.",
            "Obtain original formulas and source availability for the six health trend upstream features.",
            "Run an independent chronological holdout.",
            "Assess probability calibration.",
            "Obtain qualified review before clinical use.",
        ],
    }

    (REPORT_DIR / "ml_blocker_resolution.json").write_text(
        json.dumps(report, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )
    print("ML blocker report generated.")


if __name__ == "__main__":
    main()
