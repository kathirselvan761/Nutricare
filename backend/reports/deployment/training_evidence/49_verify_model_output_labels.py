
# ================================================================
# NUTRICARE AI
# STEP 49 - ACTUAL MODEL OUTPUT LABEL VERIFICATION
# ================================================================

import json
import hashlib
import traceback
from pathlib import Path
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd


# ================================================================
# 1. CONFIGURATION
# ================================================================

BASE_DIR = Path(__file__).resolve().parents[1]

MODEL_DIR = BASE_DIR / "models" / "optimized"

SPLIT_DIR = BASE_DIR / "data" / "splits"

SOURCE_DIR = BASE_DIR / "src"

OUTPUT_DIR = (
    BASE_DIR
    / "reports"
    / "deployment"
    / "model_validation"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

MODEL_CONFIG = {
    "food_recommendation": {
        "folder": "model1_food",
        "model_file": "food_recommendation_model.joblib",
        "target": "ordered",
        "expected_features": 28,
        "expected_classes": [0, 1],
        "report": "food_output_labels.json",
        "sources": [
            "09_prepare_interactions.py",
            "13_food_feature_engineering.py",
            "17_train_food_model.py",
            "22_optimize_food_model.py",
        ],
    },
    "dietary_compliance": {
        "folder": "model2_compliance",
        "model_file": "dietary_compliance_model.joblib",
        "target": "next_week_compliance",
        "expected_features": 8,
        "expected_classes": None,
        "report": "compliance_output_definition.json",
        "sources": [
            "10_prepare_weekly_nutrition.py",
            "14_compliance_feature_engineering.py",
            "18_train_compliance_model.py",
            "23_optimize_compliance_model.py",
        ],
    },
    "health_trend": {
        "folder": "model3_health",
        "model_file": "health_trend_model.joblib",
        "target": "next_quarter_health_trend",
        "expected_features": 14,
        "expected_classes": [0, 1, 2],
        "report": "health_output_labels.json",
        "sources": [
            "11_prepare_health_outcomes.py",
            "15_health_feature_engineering.py",
            "19_train_health_model.py",
            "24_optimize_health_model.py",
        ],
    },
}


# ================================================================
# 2. JSON UTILITIES
# ================================================================

def json_safe(value):

    if value is None or value is pd.NA:
        return None

    if isinstance(value, np.ndarray):
        return json_safe(value.tolist())

    if isinstance(value, np.generic):
        return json_safe(value.item())

    if isinstance(value, float):
        return value if np.isfinite(value) else None

    if isinstance(value, (str, int, bool)):
        return value

    if isinstance(value, dict):
        return {
            str(k): json_safe(v)
            for k, v in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]

    return str(value)


def save_json(data, filename):

    path = OUTPUT_DIR / filename

    with open(path, "w", encoding="utf-8") as file:
        json.dump(
            json_safe(data),
            file,
            indent=4,
            ensure_ascii=False,
            allow_nan=False,
        )

    print(f"Report saved: {path}")

    return path


def load_json(path):

    if not path.is_file():
        raise FileNotFoundError(path)

    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def sha256_file(path):

    digest = hashlib.sha256()

    with open(path, "rb") as file:

        for block in iter(
            lambda: file.read(1024 * 1024),
            b"",
        ):
            digest.update(block)

    return digest.hexdigest()


def require(condition, message):

    if not condition:
        raise ValueError(message)


# ================================================================
# 3. SOURCE CODE EVIDENCE EXTRACTION
# ================================================================

def extract_source_evidence(filenames):

    keywords = [
        "ordered",
        "not_ordered",
        "not ordered",
        "next_week_compliance",
        "next_quarter_health_trend",
        "health_trend",
        "label_mapping",
        "reverse_label_mapping",
        "labelencoder",
        "shift(-1)",
        "shift(1)",
        "np.clip",
        ".clip(",
        "predict_proba",
        "sort_values",
        "groupby",
        "target =",
        "target_column",
        "prediction_min",
        "prediction_max",
        "clip_predictions",
        "probability_calibrated",
        "declining",
        "improving",
        "stable",
    ]

    evidence = []

    for filename in filenames:

        path = SOURCE_DIR / filename

        if not path.is_file():

            evidence.append({
                "file": filename,
                "status": "NOT_FOUND",
            })

            continue

        lines = path.read_text(
            encoding="utf-8-sig",
            errors="replace",
        ).splitlines()

        matches = []

        for index, line in enumerate(lines):

            if any(
                keyword in line.lower()
                for keyword in keywords
            ):

                start = max(0, index - 2)

                end = min(
                    len(lines),
                    index + 4,
                )

                matches.append({
                    "line_number": index + 1,
                    "matched_line": line.strip(),
                    "context": [
                        {
                            "line": position + 1,
                            "code": lines[position],
                        }
                        for position in range(start, end)
                    ],
                })

        evidence.append({
            "file": str(path.relative_to(BASE_DIR)),
            "status": "FOUND",
            "sha256": sha256_file(path),
            "matched_lines": len(matches),
            "evidence": matches,
        })

    return evidence


# ================================================================
# 4. VERIFY MODEL ARTIFACT AND METADATA
# ================================================================

def load_model_information(config):

    folder = MODEL_DIR / config["folder"]

    model_path = folder / config["model_file"]

    metadata_path = folder / "model_metadata.json"

    require(
        model_path.is_file(),
        f"Missing model: {model_path}",
    )

    original_hash = sha256_file(model_path)

    metadata = load_json(metadata_path)

    # Load only trusted local model artifacts.
    model = joblib.load(model_path)

    metadata_target = metadata.get(
        "target",
        metadata.get("target_column"),
    )

    require(
        metadata_target == config["target"],
        f"Unexpected metadata target: {metadata_target}",
    )

    if "target_column" in metadata:

        require(
            metadata["target_column"] == config["target"],
            "Conflicting metadata target definitions",
        )

    feature_columns = metadata.get(
        "feature_columns",
        [],
    )

    require(
        len(feature_columns)
        == config["expected_features"],
        "Metadata feature count mismatch",
    )

    require(
        len(set(feature_columns))
        == len(feature_columns),
        "Duplicate metadata features",
    )

    require(
        config["target"] not in feature_columns,
        "Direct target column found in model inputs",
    )

    fitted_features = list(
        getattr(model, "feature_names_in_", [])
    )

    require(
        fitted_features == feature_columns,
        "Fitted feature order differs from metadata",
    )

    estimator = model

    while hasattr(estimator, "steps"):
        estimator = estimator.steps[-1][1]

    classes = getattr(
        estimator,
        "classes_",
        None,
    )

    actual_classes = (
        classes.tolist()
        if classes is not None
        else None
    )

    require(
        actual_classes == config["expected_classes"],
        f"Unexpected fitted classes: {actual_classes}",
    )

    return {
        "model": model,
        "estimator": estimator,
        "metadata": metadata,
        "model_path": model_path,
        "metadata_path": metadata_path,
        "original_hash": original_hash,
        "feature_columns": feature_columns,
        "actual_classes": actual_classes,
    }


# ================================================================
# 5. LOAD TRAINING TARGET
# ================================================================

def load_training_target(config, metadata):

    train_path = (
        SPLIT_DIR
        / config["folder"]
        / "train.csv"
    )

    require(
        train_path.is_file(),
        f"Missing training dataset: {train_path}",
    )

    source_hash_before = sha256_file(train_path)

    df = pd.read_csv(
        train_path,
        usecols=[config["target"]],
        low_memory=False,
    )

    require(
        not df.empty,
        "Training dataset is empty",
    )

    require(
        len(df) == metadata.get("training_rows"),
        "Training row count differs from metadata",
    )

    target = df[config["target"]]

    require(
        target.isna().sum() == 0,
        "Missing target values detected",
    )

    require(
        source_hash_before == sha256_file(train_path),
        "Training file changed during inspection",
    )

    return target, {
        "training_file": str(
            train_path.relative_to(BASE_DIR)
        ),
        "training_file_sha256": source_hash_before,
        "training_rows": len(df),
        "target_dtype": str(target.dtype),
        "missing_target_values": int(
            target.isna().sum()
        ),
        "training_file_unchanged": True,
        "row_count_matches_metadata": True,
        "exact_fit_provenance_verified": False,
    }


# ================================================================
# 6. FOOD MODEL OUTPUT VERIFICATION
# ================================================================

def verify_food_output(target, information):

    numeric_target = pd.to_numeric(
        target,
        errors="raise",
    )

    unique_values = sorted(
        numeric_target.unique().tolist()
    )

    require(
        unique_values == [0, 1],
        f"Unexpected food target values: {unique_values}",
    )

    counts = numeric_target.value_counts()

    metadata = information["metadata"]

    require(
        hasattr(information["model"], "predict_proba"),
        "Food probability output unavailable",
    )

    distribution = {}

    for class_id in [0, 1]:

        count = int(counts.get(class_id, 0))

        distribution[str(class_id)] = {
            "count": count,
            "percentage": count / len(target) * 100,
        }

    return {
        "task_type": "binary_classification",
        "target_column": "ordered",
        "model_task": metadata.get("model_task"),
        "output_type": "integer_class_identifier",
        "output_classes": [0, 1],
        "class_mapping": {
            "0": "not_ordered",
            "1": "ordered",
        },
        "class_mapping_status": (
            "EXPECTED_BINARY_SEMANTICS;"
            " SOURCE_DEFINITION_REVIEW_REQUIRED"
        ),
        "class_identifiers_verified": True,
        "target_distribution": distribution,
        "probability_supported": True,
        "probability_class_order": (
            information["actual_classes"]
        ),
        "probability_range": [0.0, 1.0],
        "probability_calibrated": metadata.get(
            "probability_calibrated"
        ),
        "ranking_score_definition": (
            "Model probability assigned to class 1, "
            "subject to confirmation of ordered semantics."
        ),
        "clinical_food_suitability_prediction": False,
        "prediction_accuracy_from_probability": False,
        "verification_status": (
            "REVIEW_REQUIRED"
        ),
    }


# ================================================================
# 7. COMPLIANCE MODEL OUTPUT VERIFICATION
# ================================================================

def verify_compliance_output(target, information):

    numeric_target = pd.to_numeric(
        target,
        errors="raise",
    )

    require(
        np.isfinite(numeric_target).all(),
        "Non-finite compliance target values",
    )

    require(
        numeric_target.between(0, 1).all(),
        "Compliance target outside [0, 1]",
    )

    metadata = information["metadata"]

    require(
        metadata.get("prediction_min") == 0.0,
        "Unexpected prediction minimum",
    )

    require(
        metadata.get("prediction_max") == 1.0,
        "Unexpected prediction maximum",
    )

    require(
        metadata.get("clip_predictions_at_inference")
        is True,
        "Inference clipping metadata not confirmed",
    )

    require(
        metadata.get("prediction_clipping_required")
        is True,
        "Prediction clipping requirement not confirmed",
    )

    require(
        not hasattr(
            information["model"],
            "predict_proba",
        ),
        "Unexpected probability method for regressor",
    )

    return {
        "task_type": "regression",
        "target_column": "next_week_compliance",
        "model_task": metadata.get("model_task"),
        "prediction_horizon": "next_week",
        "output_type": "floating_point_number",
        "output_unit": "decimal_compliance_score",
        "observed_target_minimum": float(
            numeric_target.min()
        ),
        "observed_target_maximum": float(
            numeric_target.max()
        ),
        "target_mean": float(
            numeric_target.mean()
        ),
        "target_median": float(
            numeric_target.median()
        ),
        "target_standard_deviation": float(
            numeric_target.std()
        ),
        "configured_output_range": [0.0, 1.0],
        "raw_regressor_output_guaranteed_bounded": False,
        "prediction_clipping_required": True,
        "clipping_formula": (
            "float(np.clip(raw_prediction, 0.0, 1.0))"
        ),
        "percentage_conversion": (
            "clipped_prediction * 100"
        ),
        "probability_supported": False,
        "confidence_score_supported": False,
        "actual_api_clipping_verified": False,
        "historical_formula_verified": False,
        "verification_status": "SUCCESS",
    }


# ================================================================
# 8. HEALTH MODEL OUTPUT VERIFICATION
# ================================================================

def verify_health_output(target, information):

    metadata = information["metadata"]

    expected_mapping = {
        "declining": 0,
        "improving": 1,
        "stable": 2,
    }

    expected_reverse_mapping = {
        "0": "declining",
        "1": "improving",
        "2": "stable",
    }

    actual_mapping = metadata.get(
        "label_mapping"
    )

    reverse_mapping = metadata.get(
        "reverse_label_mapping"
    )

    require(
        actual_mapping == expected_mapping,
        f"Unexpected health label mapping: {actual_mapping}",
    )

    require(
        reverse_mapping == expected_reverse_mapping,
        "Reverse label mapping mismatch",
    )

    expected_labels = [
        "declining",
        "improving",
        "stable",
    ]

    for key in [
        "target_classes",
        "output_labels",
        "label_classes",
        "class_names",
    ]:

        require(
            metadata.get(key) == expected_labels,
            f"Inconsistent health metadata: {key}",
        )

    actual_labels = sorted(
        target.astype(str).unique().tolist()
    )

    require(
        actual_labels == sorted(expected_labels),
        f"Unexpected health target labels: {actual_labels}",
    )

    encoded_target = target.map(
        actual_mapping
    )

    require(
        encoded_target.notna().all(),
        "Health label encoding failed",
    )

    require(
        sorted(encoded_target.unique().tolist())
        == information["actual_classes"],
        "Encoded targets differ from fitted classes",
    )

    require(
        hasattr(information["model"], "predict_proba"),
        "Health probability output unavailable",
    )

    counts = target.value_counts()

    distribution = {}

    for label, class_id in actual_mapping.items():

        count = int(counts.get(label, 0))

        distribution[str(class_id)] = {
            "label": label,
            "count": count,
            "percentage": count / len(target) * 100,
        }

    return {
        "task_type": "multiclass_classification",
        "target_column": "next_quarter_health_trend",
        "model_task": metadata.get("model_task"),
        "prediction_horizon": "next_quarter",
        "output_type": "integer_class_identifier",
        "output_classes": [0, 1, 2],
        "label_mapping": actual_mapping,
        "reverse_label_mapping": reverse_mapping,
        "class_mapping_verified": True,
        "target_distribution": distribution,
        "probability_supported": True,
        "probability_class_order": (
            information["actual_classes"]
        ),
        "probability_range": [0.0, 1.0],
        "probability_calibrated": metadata.get(
            "probability_calibrated"
        ),
        "health_trend_input_present": (
            "health_trend"
            in information["feature_columns"]
        ),
        "target_leakage_audit": "PENDING_STEP_50",
        "clinical_diagnosis_supported": False,
        "verification_status": "SUCCESS",
    }


# ================================================================
# 9. INSPECT INDIVIDUAL MODEL
# ================================================================

def inspect_model(model_name, config):

    print("\n" + "=" * 65)
    print(f"MODEL: {model_name.upper()}")
    print("=" * 65)

    information = load_model_information(
        config
    )

    metadata = information["metadata"]

    target, dataset_information = (
        load_training_target(
            config,
            metadata,
        )
    )

    print("Model loading: SUCCESS")

    print(
        "Estimator:",
        type(information["estimator"]).__name__,
    )

    print("Target:", config["target"])

    print(
        "Training rows:",
        f"{len(target):,}",
    )

    print(
        "Fitted classes:",
        information["actual_classes"],
    )

    print("Feature alignment: PASS")
    print("Training row count: PASS")

    if model_name == "food_recommendation":

        output_definition = verify_food_output(
            target,
            information,
        )

    elif model_name == "dietary_compliance":

        output_definition = verify_compliance_output(
            target,
            information,
        )

    elif model_name == "health_trend":

        output_definition = verify_health_output(
            target,
            information,
        )

    else:

        raise ValueError(
            f"Unknown model: {model_name}"
        )

    source_evidence = extract_source_evidence(
        config["sources"]
    )

    missing_sources = [
        item["file"]
        for item in source_evidence
        if item["status"] != "FOUND"
    ]

    if missing_sources:

        output_definition["verification_status"] = (
            "REVIEW_REQUIRED"
        )

    final_hash = sha256_file(
        information["model_path"]
    )

    require(
        final_hash == information["original_hash"],
        "Model file integrity check failed",
    )

    report = {
        "project": "NutriCare AI",
        "step": 49,
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "model_name": model_name,
        "status": output_definition[
            "verification_status"
        ],
        "estimator": type(
            information["estimator"]
        ).__name__,
        "model_file": str(
            information["model_path"].relative_to(
                BASE_DIR
            )
        ),
        "model_sha256": final_hash,
        "model_file_unchanged": True,
        "metadata_file": str(
            information["metadata_path"].relative_to(
                BASE_DIR
            )
        ),
        "metadata_sha256": sha256_file(
            information["metadata_path"]
        ),
        "feature_count": len(
            information["feature_columns"]
        ),
        "dataset_information": dataset_information,
        "output_definition": output_definition,
        "source_code_evidence": source_evidence,
        "missing_source_files": missing_sources,
        "source_semantic_review_completed": False,
        "metadata_safety_flags": {
            "is_synthetic": metadata.get(
                "is_synthetic"
            ),
            "clinical_validation": metadata.get(
                "clinical_validation"
            ),
            "deployment_ready": metadata.get(
                "deployment_ready"
            ),
            "fresh_holdout_required": metadata.get(
                "fresh_holdout_required"
            ),
        },
        "metadata_consistency_notes": (
            [
                "Compare outperformed_baselines "
                "and baseline_passed against "
                "the final evaluation report."
            ]
            if model_name == "health_trend"
            else []
        ),
        "validation_dataset_used": False,
        "test_dataset_used": False,
        "model_retraining": False,
        "prediction_test_performed": False,
        "clinical_use_allowed": False,
    }

    print("\nOUTPUT DEFINITION")
    print("-" * 65)

    print(
        json.dumps(
            json_safe(output_definition),
            indent=4,
            ensure_ascii=False,
        )
    )

    print("\nSOURCE CODE EVIDENCE")

    for item in source_evidence:

        print(
            item["file"],
            "-",
            item["status"],
            "- matches:",
            item.get("matched_lines", 0),
        )

    print("\nModel file integrity: PASS")

    print("Status:", report["status"])

    save_json(
        report,
        config["report"],
    )

    return report


# ================================================================
# 10. MAIN EXECUTION
# ================================================================

def main():

    print("=" * 65)
    print("NUTRICARE AI - STEP 49")
    print("ACTUAL MODEL OUTPUT LABEL VERIFICATION")
    print("=" * 65)

    print(f"Project directory: {BASE_DIR}")

    print(f"Output directory: {OUTPUT_DIR}")

    results = {}

    combined_definitions = {}

    passed = 0
    review_required = 0
    failed = 0

    for model_name, config in MODEL_CONFIG.items():

        try:

            report = inspect_model(
                model_name,
                config,
            )

            if report["status"] == "SUCCESS":
                passed += 1

            else:
                review_required += 1

            results[model_name] = {
                "status": report["status"],
                "target": config["target"],
                "feature_count": report[
                    "feature_count"
                ],
                "training_rows": report[
                    "dataset_information"
                ]["training_rows"],
                "model_file_unchanged": True,
                "report": config["report"],
            }

            combined_definitions[model_name] = (
                report["output_definition"]
            )

        except Exception as error:

            failed += 1

            results[model_name] = {
                "status": "FAILED",
                "error": str(error),
            }

            print(f"\nERROR: {error}")

            traceback.print_exc()

    if failed > 0:

        overall_status = "FAILED"

    elif review_required > 0:

        overall_status = "REVIEW_REQUIRED"

    else:

        overall_status = "SUCCESS"

    combined_report = {
        "project": "NutriCare AI",
        "step": 49,
        "status": overall_status,
        "models": combined_definitions,
        "clinical_use_allowed": False,
    }

    save_json(
        combined_report,
        "output_label_mapping.json",
    )

    summary = {
        "project": "NutriCare AI",
        "step": 49,
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "total_models": 3,
        "models_passed": passed,
        "models_requiring_review": review_required,
        "models_failed": failed,
        "model_results": results,
        "output_verification_status": overall_status,
        "food_binary_semantics_review": "PENDING",
        "health_target_leakage_audit": "PENDING",
        "historical_feature_formulas": "PENDING",
        "actual_api_response_verification": "PENDING",
        "source_semantic_review_completed": False,
        "model_retraining": False,
        "validation_dataset_used": False,
        "test_dataset_used": False,
        "clinical_use_allowed": False,
    }

    save_json(
        summary,
        "output_verification_summary.json",
    )

    print("\n" + "=" * 65)
    print("FINAL OUTPUT VERIFICATION SUMMARY")
    print("=" * 65)

    print(f"Total models: 3")
    print(f"Models passed: {passed}")
    print(f"Models requiring review: {review_required}")
    print(f"Models failed: {failed}")

    for model_name, result in results.items():

        print(f"\n{model_name.upper()}")

        print("Status:", result["status"])

        if result["status"] != "FAILED":

            print("Target:", result["target"])

            print(
                "Training rows:",
                result["training_rows"],
            )

    print("\nModel retraining: False")
    print("Test dataset used: False")
    print("Clinical use allowed: False")

    print(f"\nSTEP 49 STATUS: {overall_status}")

    if failed == 0:

        print(
            "NEXT: REVIEW FOOD LABEL SOURCE EVIDENCE"
        )

        print(
            "THEN STEP 50: HEALTH TARGET LEAKAGE AUDIT"
        )

    else:

        print("Resolve verification errors first.")

    print("=" * 65)

    if failed > 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
