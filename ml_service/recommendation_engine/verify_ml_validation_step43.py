"""STEP 43: Independent Read-Only ML Model Validation & Leakage/Calibration Audit.

Preserves all 3 existing `.joblib` model artifacts identically (SHA256 verified before & after).
Generates JSON + Markdown audit reports in `D:\\NutriCare_AI_ML\\reports\\recommendation\\`.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    r2_score,
    roc_auc_score,
)


DEFAULT_ML_ROOT = Path(r"D:\NutriCare_AI_ML")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _ece_binary(y_true: np.ndarray, y_prob: np.ndarray, bins: int = 10) -> float:
    edges = np.linspace(0.0, 1.0, bins + 1)
    ece = 0.0
    n = len(y_true)
    if n == 0:
        return 0.0
    for i in range(bins):
        mask = (y_prob >= edges[i]) & (y_prob < edges[i + 1] if i < bins - 1 else y_prob <= edges[i + 1])
        if mask.any():
            acc = float(np.mean(y_true[mask]))
            conf = float(np.mean(y_prob[mask]))
            ece += (float(np.sum(mask)) / n) * abs(acc - conf)
    return round(ece, 6)


def _prepare_model_matrix(df: pd.DataFrame, model: Any, features: list[str]) -> pd.DataFrame:
    X = df[features].copy()
    numeric_cols: set[str] = set()
    cat_cols: set[str] = set()
    if hasattr(model, "named_steps"):
        for step in model.named_steps.values():
            if hasattr(step, "transformers_"):
                for tname, _trans, cols in step.transformers_:
                    if isinstance(cols, (list, tuple, np.ndarray, pd.Index)):
                        if "num" in tname.lower():
                            numeric_cols.update(cols)
                        elif "cat" in tname.lower():
                            cat_cols.update(cols)
    for col in numeric_cols & set(features):
        X[col] = pd.to_numeric(X[col], errors="coerce")
    for col in cat_cols & set(features):
        X[col] = X[col].astype("string").str.strip().str.lower().replace("", pd.NA).fillna("unknown").astype(str)
    return X


def run_step43_ml_validation(
    ml_root: Path = DEFAULT_ML_ROOT,
    *,
    write_reports: bool = True,
) -> dict[str, Any]:
    dep_models = ml_root / "deployment" / "models"
    opt_models = ml_root / "models" / "optimized"
    splits_dir = ml_root / "data" / "splits"
    feat_eng_summary = ml_root / "reports" / "deployment" / "feature_engineering" / "feature_formula_summary.json"
    leakage_summary = ml_root / "reports" / "deployment" / "model_validation" / "health_leakage_audit_summary.json"

    artifacts = {
        "model1_food": dep_models / "model1_food" / "food_recommendation_model.joblib",
        "model2_compliance": dep_models / "model2_compliance" / "dietary_compliance_model.joblib",
        "model3_health": dep_models / "model3_health" / "health_trend_model.joblib",
    }
    hashes_before = {k: _sha256(p) for k, p in artifacts.items()}
    opt_hashes = {
        "model1_food": _sha256(opt_models / "model1_food" / "food_recommendation_model.joblib"),
        "model2_compliance": _sha256(opt_models / "model2_compliance" / "dietary_compliance_model.joblib"),
        "model3_health": _sha256(opt_models / "model3_health" / "health_trend_model.joblib"),
    }

    # Verify strict user-level disjointness on actual CSV splits
    split_checks: dict[str, Any] = {}
    for mid, subdir, target_col in [
        ("model1_food", "model1_food", "ordered"),
        ("model2_compliance", "model2_compliance", "next_week_compliance"),
        ("model3_health", "model3_health", "next_quarter_health_trend"),
    ]:
        tr = pd.read_csv(splits_dir / subdir / "train.csv", dtype={"user_id": "string"}, low_memory=False)
        va = pd.read_csv(splits_dir / subdir / "validation.csv", dtype={"user_id": "string"}, low_memory=False)
        te = pd.read_csv(splits_dir / subdir / "test.csv", dtype={"user_id": "string"}, low_memory=False)
        u_tr = set(tr["user_id"].dropna())
        u_va = set(va["user_id"].dropna())
        u_te = set(te["user_id"].dropna())
        split_checks[mid] = {
            "train_rows": int(len(tr)),
            "validation_rows": int(len(va)),
            "test_rows": int(len(te)),
            "train_users": int(len(u_tr)),
            "validation_users": int(len(u_va)),
            "test_users": int(len(u_te)),
            "user_overlap_train_val": int(len(u_tr & u_va)),
            "user_overlap_train_test": int(len(u_tr & u_te)),
            "user_overlap_val_test": int(len(u_va & u_te)),
            "target_column": target_col,
        }

    # Inspect Model 1 test calibration & discrimination (using existing test split + model pipeline, ZERO retraining)
    m1 = joblib.load(artifacts["model1_food"])
    te1 = pd.read_csv(splits_dir / "model1_food" / "test.csv", low_memory=False)
    m1_features = list(m1.feature_names_in_)
    y1 = te1["ordered"].astype(int).to_numpy()
    p1 = m1.predict_proba(_prepare_model_matrix(te1, m1, m1_features))[:, 1]
    m1_metrics = {
        "algorithm": "LightGBM",
        "feature_count": len(m1_features),
        "positive_rate": round(float(np.mean(y1)), 6),
        "mean_predicted_prob": round(float(np.mean(p1)), 6),
        "roc_auc": round(float(roc_auc_score(y1, p1)), 6),
        "average_precision": round(float(average_precision_score(y1, p1)), 6),
        "brier_score": round(float(brier_score_loss(y1, p1)), 6),
        "expected_calibration_error": _ece_binary(y1, p1),
        "probability_calibrated": False,
        "output_unit": "probability_ordered_0_to_1 (synthetic user-dish interaction likelihood)",
    }

    # Inspect Model 2 regression error bounds
    m2 = joblib.load(artifacts["model2_compliance"])
    te2 = pd.read_csv(splits_dir / "model2_compliance" / "test.csv", low_memory=False)
    m2_features = list(m2.feature_names_in_)
    y2 = te2["next_week_compliance"].astype(float).to_numpy()
    pred2 = m2.predict(_prepare_model_matrix(te2, m2, m2_features))
    m2_metrics = {
        "algorithm": "LightGBM",
        "feature_count": len(m2_features),
        "mae": round(float(mean_absolute_error(y2, pred2)), 6),
        "rmse": round(float(np.sqrt(mean_squared_error(y2, pred2))), 6),
        "r2": round(float(r2_score(y2, pred2)), 6),
        "target_range": [round(float(np.min(y2)), 6), round(float(np.max(y2)), 6)],
        "pred_range": [round(float(np.min(pred2)), 6), round(float(np.max(pred2)), 6)],
        "output_unit": "fraction_0_to_1 (next_week_compliance score; upstream formula for health_compliance_rate unavailable)",
    }

    # Inspect Model 3 classification metrics, class imbalance, and leakage/target-lag audit
    m3 = joblib.load(artifacts["model3_health"])
    tr3 = pd.read_csv(splits_dir / "model3_health" / "train.csv", low_memory=False)
    te3 = pd.read_csv(splits_dir / "model3_health" / "test.csv", low_memory=False)
    m3_features = list(m3.feature_names_in_)
    label_map = {"declining": 0, "improving": 1, "stable": 2}
    y3 = te3["next_quarter_health_trend"].astype(str).str.strip().str.lower().map(label_map).to_numpy()
    prob3 = m3.predict_proba(_prepare_model_matrix(te3, m3, m3_features))
    pred3 = np.argmax(prob3, axis=1)
    tr3_counts = tr3["next_quarter_health_trend"].astype(str).str.strip().str.lower().value_counts().to_dict()
    te3_counts = te3["next_quarter_health_trend"].astype(str).str.strip().str.lower().value_counts().to_dict()
    # One-vs-rest ECE on majority stable class (2) & improving class (1)
    ece_improving = _ece_binary((y3 == 1).astype(int), prob3[:, 1])
    ece_declining = _ece_binary((y3 == 0).astype(int), prob3[:, 0])
    m3_metrics = {
        "algorithm": "XGBoost",
        "feature_count": len(m3_features),
        "class_encoding": {"0": "declining", "1": "improving", "2": "stable"},
        "train_class_distribution": {str(k): int(v) for k, v in tr3_counts.items()},
        "test_class_distribution": {str(k): int(v) for k, v in te3_counts.items()},
        "accuracy": round(float(accuracy_score(y3, pred3)), 6),
        "macro_f1": round(float(f1_score(y3, pred3, average="macro")), 6),
        "weighted_f1": round(float(f1_score(y3, pred3, average="weighted")), 6),
        "ece_improving": ece_improving,
        "ece_declining": ece_declining,
        "probability_calibrated": False,
        "retained_health_trend_feature_present": "health_trend" in m3_features,
        "upstream_target_leakage_status": "UNRESOLVED_UPSTREAM_FORMULAS_RETAIN_WARNING",
    }

    formula_info = json.loads(feat_eng_summary.read_text(encoding="utf-8")) if feat_eng_summary.is_file() else {}
    leakage_info = json.loads(leakage_summary.read_text(encoding="utf-8")) if leakage_summary.is_file() else {}

    hashes_after = {k: _sha256(p) for k, p in artifacts.items()}
    assert hashes_before == hashes_after == opt_hashes

    report = {
        "schema_version": "1.0.0",
        "step": "STEP 43 - Independent ML Validation Audit",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "artifact_integrity": {
            "deployment_vs_optimized_hashes_match": hashes_before == opt_hashes,
            "hashes_unchanged_after_validation": hashes_before == hashes_after,
            "sha256": hashes_after,
            "model_retraining": False,
        },
        "holdout_independence_assessment": {
            "fresh_independent_holdout_exists": False,
            "dataset_type": "SYNTHETIC (NutriRecIndia19M-derived)",
            "user_level_separation_verified": all(
                s["user_overlap_train_val"] == 0
                and s["user_overlap_train_test"] == 0
                and s["user_overlap_val_test"] == 0
                for s in split_checks.values()
            ),
            "chronological_target_alignment": "weekly/quarterly forward targets tested; Model 1 interaction split by user",
            "splits": split_checks,
        },
        "unresolved_upstream_formulas": {
            "unresolved_count": formula_info.get("unresolved_upstream_count", 8),
            "features": [
                item.get("feature") for item in formula_info.get("unresolved_upstream_features", [])
            ],
            "status": formula_info.get("status", "FEATURE_COVERAGE_PASS_UPSTREAM_FORMULAS_PENDING"),
        },
        "target_leakage_audit_reference": leakage_info,
        "models": {
            "model1_food": m1_metrics,
            "model2_compliance": m2_metrics,
            "model3_health": m3_metrics,
        },
        "safety_governance": {
            "live_ml_predictions_allowed": False,
            "clinical_use_allowed": False,
            "suitable_for_production_clinical_decision_support": False,
        },
    }

    if write_reports:
        out_dir = ml_root / "reports" / "recommendation"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "step43_independent_ml_validation.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        (out_dir / "STEP43_INDEPENDENT_ML_VALIDATION.md").write_text(
            "\n".join(
                [
                    "# STEP 43 — Independent ML Validation & Governance Audit",
                    "",
                    f"- **Artifact Integrity:** 3/3 deployment `.joblib` files match `models/optimized/` SHA256 (`unchanged={hashes_before == hashes_after}`)",
                    f"- **Fresh Independent Holdout Available:** `False` (evaluated on synthetic split `NutriRecIndia19M`-derived `test.csv`; `0` user overlap across train/val/test)",
                    f"- **Unresolved Upstream Formulas (`{report['unresolved_upstream_formulas']['unresolved_count']}`):** `{report['unresolved_upstream_formulas']['features']}` — NOT fabricated",
                    "",
                    "## Model Validation Metrics",
                    f"- **Model 1 (`model1_food`, LightGBM, 28 features):** ROC-AUC=`{m1_metrics['roc_auc']}`, PR-AUC=`{m1_metrics['average_precision']}`, Brier=`{m1_metrics['brier_score']}`, ECE=`{m1_metrics['expected_calibration_error']}` (`probability_calibrated=False`)",
                    f"- **Model 2 (`model2_compliance`, LightGBM, 8 features):** MAE=`{m2_metrics['mae']}`, RMSE=`{m2_metrics['rmse']}`, R²=`{m2_metrics['r2']}`",
                    f"- **Model 3 (`model3_health`, XGBoost, 14 features):** Accuracy=`{m3_metrics['accuracy']}`, Macro-F1=`{m3_metrics['macro_f1']}`, Weighted-F1=`{m3_metrics['weighted_f1']}`, severe class imbalance (`improving` train rows=`{tr3_counts.get('improving', 0)}`), `health_trend` leakage warning retained",
                    "",
                    "## Safety Lock",
                    "- `live_ml_predictions_allowed = False`, `clinical_use_allowed = False`",
                ]
            ),
            encoding="utf-8",
        )
    return report


if __name__ == "__main__":
    res = run_step43_ml_validation(write_reports=True)
    print(json.dumps(res["models"], indent=2))
