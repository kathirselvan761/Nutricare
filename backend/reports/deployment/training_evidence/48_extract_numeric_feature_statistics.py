
# ================================================================
# NUTRICARE AI
# STEP 48 - NUMERIC FEATURE STATISTICS
# ================================================================

import json
import hashlib
import traceback
from pathlib import Path
from datetime import datetime, timezone

import numpy as np
import pandas as pd


# ================================================================
# 1. CONFIGURATION
# ================================================================

BASE_DIR = Path(__file__).resolve().parents[1]

PREPROCESSING_DIR = (
    BASE_DIR
    / "reports"
    / "deployment"
    / "preprocessing"
)

OUTPUT_DIR = (
    BASE_DIR
    / "reports"
    / "deployment"
    / "feature_engineering"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

MODEL_CONFIG = {
    "food_recommendation": {
        "folder": "model1_food",
        "preprocessing": "food_preprocessing.json",
        "expected_numeric_features": 17,
        "output": "food_numeric_statistics.json",
    },
    "dietary_compliance": {
        "folder": "model2_compliance",
        "preprocessing": "compliance_preprocessing.json",
        "expected_numeric_features": 8,
        "output": "compliance_numeric_statistics.json",
    },
    "health_trend": {
        "folder": "model3_health",
        "preprocessing": "health_preprocessing.json",
        "expected_numeric_features": 13,
        "output": "health_numeric_statistics.json",
    },
}


# ================================================================
# 2. JSON UTILITIES
# ================================================================

def json_safe(value):

    if value is None or value is pd.NA:
        return None

    if isinstance(value, np.generic):
        return json_safe(value.item())

    if isinstance(value, np.ndarray):
        return json_safe(value.tolist())

    if isinstance(value, float):
        return value if np.isfinite(value) else None

    if isinstance(value, (str, int, bool)):
        return value

    if isinstance(value, Path):
        return str(value)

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


def calculate_sha256(path):

    digest = hashlib.sha256()

    with open(path, "rb") as file:

        for block in iter(
            lambda: file.read(1024 * 1024),
            b"",
        ):
            digest.update(block)

    return digest.hexdigest()


# ================================================================
# 3. LOAD TRAINING DATASET
# ================================================================

def find_training_file(config):

    train_path = (
        BASE_DIR
        / "data"
        / "splits"
        / config["folder"]
        / "train.csv"
    )

    if not train_path.is_file():

        raise FileNotFoundError(
            f"Expected training file not found: "
            f"{train_path}\n"
            "Verify the actual optimized model training "
            "dataset before changing this path."
        )

    return train_path


# ================================================================
# 4. EXTRACT VERIFIED NUMERIC FEATURES
# ================================================================

def extract_numeric_features(report, expected_count):

    operations = report["preprocessing_operations"]

    numeric_features = []
    fitted_medians = {}

    for imputer in operations["imputers"]:

        if imputer["strategy"] != "median":
            continue

        features = imputer["features"]

        statistics = imputer.get(
            "statistics_by_feature"
        )

        if not isinstance(statistics, dict):

            raise ValueError(
                "Fitted median mapping unavailable"
            )

        for feature in features:

            if feature in numeric_features:

                raise ValueError(
                    f"Duplicate numeric feature: {feature}"
                )

            if feature not in statistics:

                raise ValueError(
                    f"Missing fitted statistic: {feature}"
                )

            numeric_features.append(feature)

            fitted_medians[feature] = statistics[feature]

    if len(numeric_features) != expected_count:

        raise ValueError(
            f"Expected {expected_count} numeric features, "
            f"found {len(numeric_features)}"
        )

    return numeric_features, fitted_medians


# ================================================================
# 5. CALCULATE NUMERIC STATISTICS
# ================================================================

def calculate_feature_statistics(
    series,
    feature_name,
    fitted_median,
):

    total_rows = len(series)

    original_missing = int(series.isna().sum())

    numeric = pd.to_numeric(
        series,
        errors="coerce",
    )

    invalid_numeric_count = int(
        (series.notna() & numeric.isna()).sum()
    )

    infinity_count = int(
        np.isinf(numeric).sum()
    )

    numeric = numeric.replace(
        [np.inf, -np.inf],
        np.nan,
    )

    valid = numeric.dropna()

    valid_count = len(valid)

    missing_count = int(numeric.isna().sum())

    result = {
        "feature_name": feature_name,
        "source_dtype": str(series.dtype),
        "total_rows": total_rows,
        "valid_numeric_count": valid_count,
        "original_missing_count": original_missing,
        "invalid_numeric_count": invalid_numeric_count,
        "infinity_count": infinity_count,
        "total_unusable_count": missing_count,
        "missing_percentage": (
            missing_count / total_rows * 100
            if total_rows else None
        ),
        "unique_numeric_values": int(valid.nunique()),
        "fitted_imputer_strategy": "median",
        "fitted_imputer_median": fitted_median,
        "observed_training_range": {
            "minimum": None,
            "maximum": None,
        },
        "distribution": {},
        "unit": None,
        "unit_verification_status": "PENDING_SOURCE_REVIEW",
        "acceptable_input_range": None,
        "acceptable_range_status": "NOT_VERIFIED",
        "clinical_range_verified": False,
        "feature_formula": None,
        "formula_verification_status": "PENDING_STEP_51",
    }

    if valid_count == 0:

        result["status"] = "NO_VALID_NUMERIC_VALUES"

        return result

    observed_median = float(valid.median())

    result["observed_training_range"] = {
        "minimum": float(valid.min()),
        "maximum": float(valid.max()),
    }

    result["distribution"] = {
        "mean": float(valid.mean()),
        "median": observed_median,
        "standard_deviation": (
            float(valid.std(ddof=1))
            if valid_count > 1 else None
        ),
        "p01": float(valid.quantile(0.01)),
        "p05": float(valid.quantile(0.05)),
        "p25": float(valid.quantile(0.25)),
        "p50": float(valid.quantile(0.50)),
        "p75": float(valid.quantile(0.75)),
        "p95": float(valid.quantile(0.95)),
        "p99": float(valid.quantile(0.99)),
        "zero_count": int((valid == 0).sum()),
        "negative_count": int((valid < 0).sum()),
        "positive_count": int((valid > 0).sum()),
    }

    result["observed_integer_like"] = bool(
        np.all(valid == np.floor(valid))
    )

    result["observed_binary"] = bool(
        valid.isin([0, 1]).all()
    )

    result["constant_feature"] = bool(
        valid.nunique() == 1
    )

    # Compare extracted fitted median with observed median.
    # A mismatch requires source-data investigation.

    if isinstance(fitted_median, (int, float)):

        difference = abs(
            observed_median - fitted_median
        )

        result["imputer_median_comparison"] = {
            "observed_median": observed_median,
            "fitted_median": fitted_median,
            "absolute_difference": difference,
            "matches": bool(
                np.isclose(
                    observed_median,
                    fitted_median,
                    rtol=1e-7,
                    atol=1e-9,
                )
            ),
        }

    else:

        result["imputer_median_comparison"] = {
            "matches": None,
            "reason": "Fitted median unavailable",
        }

    result["status"] = (
        "REVIEW_REQUIRED"
        if invalid_numeric_count > 0
        or infinity_count > 0
        else "SUCCESS"
    )

    return result


# ================================================================
# 6. INSPECT INDIVIDUAL MODEL DATA
# ================================================================

def inspect_model(model_name, config):

    print("\n" + "=" * 65)
    print(f"MODEL: {model_name.upper()}")
    print("=" * 65)

    preprocessing_path = (
        PREPROCESSING_DIR
        / config["preprocessing"]
    )

    preprocessing = load_json(
        preprocessing_path
    )

    if preprocessing.get("status") != "SUCCESS":

        raise ValueError(
            "Step 47 preprocessing report is not successful"
        )

    numeric_features, fitted_medians = (
        extract_numeric_features(
            preprocessing,
            config["expected_numeric_features"],
        )
    )

    train_path = find_training_file(config)

    print(f"Training file: {train_path}")

    print(
        f"Numeric features: {len(numeric_features)}"
    )

    # Verify columns before reading the training data.

    available_columns = pd.read_csv(
        train_path,
        nrows=0,
    ).columns.tolist()

    missing_features = [
        feature
        for feature in numeric_features
        if feature not in available_columns
    ]

    if missing_features:

        raise ValueError(
            f"Missing training features: "
            f"{missing_features}"
        )

    # Load numeric model features only.
    # Do not load user identifiers or unrelated fields.

    source_hash_before = calculate_sha256(
        train_path
    )

    df = pd.read_csv(
        train_path,
        usecols=numeric_features,
        low_memory=False,
    )

    if df.empty:

        raise ValueError(
            "Training dataset is empty"
        )

    print(f"Training rows: {len(df):,}")
    print("Feature alignment: PASS")

    feature_results = {}

    median_matches = 0
    median_mismatches = 0
    median_unavailable = 0
    features_requiring_review = 0

    print("\nNUMERIC FEATURE STATISTICS")
    print("-" * 65)

    for feature in numeric_features:

        result = calculate_feature_statistics(
            df[feature],
            feature,
            fitted_medians[feature],
        )

        feature_results[feature] = result

        comparison = result.get(
            "imputer_median_comparison",
            {},
        )

        matches = comparison.get("matches")

        if matches is True:
            median_matches += 1

        elif matches is False:
            median_mismatches += 1

        else:
            median_unavailable += 1

        if result["status"] != "SUCCESS":
            features_requiring_review += 1

        print(f"\nFeature: {feature}")

        print(
            "  Minimum:",
            result["observed_training_range"]["minimum"],
        )

        print(
            "  Maximum:",
            result["observed_training_range"]["maximum"],
        )

        print(
            "  Median:",
            result["distribution"].get("median"),
        )

        print(
            "  Fitted median:",
            result["fitted_imputer_median"],
        )

        print(
            "  Median match:",
            matches,
        )

        print(
            "  Missing values:",
            result["total_unusable_count"],
        )

    source_hash_after = calculate_sha256(
        train_path
    )

    if source_hash_before != source_hash_after:

        raise RuntimeError(
            "Training file changed during inspection"
        )

    review_required = (
        median_mismatches > 0
        or median_unavailable > 0
        or features_requiring_review > 0
    )

    report = {
        "project": "NutriCare AI",
        "step": 48,
        "model_name": model_name,
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "status": (
            "REVIEW_REQUIRED"
            if review_required
            else "SUCCESS"
        ),
        "training_source": str(
            train_path.relative_to(BASE_DIR)
        ),
        "training_source_sha256": source_hash_before,
        "training_source_unchanged": True,
        "training_source_provenance": (
            "EXPECTED_TRAIN_SPLIT;"
            " EXACT_FIT_SOURCE_REQUIRES_TRAINING_CODE_REVIEW"
        ),
        "training_rows": len(df),
        "numeric_feature_count": len(numeric_features),
        "numeric_features": numeric_features,
        "median_matches": median_matches,
        "median_mismatches": median_mismatches,
        "median_unavailable": median_unavailable,
        "features_requiring_review": (
            features_requiring_review
        ),
        "feature_statistics": feature_results,
        "validation_dataset_used": False,
        "test_dataset_used": False,
        "model_retraining": False,
        "model_files_modified": False,
        "prediction_test_performed": False,
        "clinical_use_allowed": False,
        "limitations": [
            "Observed ranges are not clinical limits.",
            "Feature units require source verification.",
            "Matching medians do not prove training provenance.",
            "Historical formulas require source-code review.",
            "Statistics must not be used to invent input values.",
        ],
    }

    print("\nMODEL STATISTICS SUMMARY")
    print("-" * 65)

    print(f"Numeric features: {len(numeric_features)}")
    print(f"Median matches: {median_matches}")
    print(f"Median mismatches: {median_mismatches}")
    print(f"Median unavailable: {median_unavailable}")
    print(f"Status: {report['status']}")

    save_json(report, config["output"])

    return report


# ================================================================
# 7. MAIN EXECUTION
# ================================================================

def main():

    print("=" * 65)
    print("NUTRICARE AI - STEP 48")
    print("NUMERIC FEATURE STATISTICS")
    print("=" * 65)

    print(f"Project directory: {BASE_DIR}")
    print(f"Output directory: {OUTPUT_DIR}")

    results = {}
    combined_statistics = {}

    passed = 0
    review_required = 0
    failed = 0

    total_numeric_features = 0
    total_median_matches = 0
    total_median_mismatches = 0
    total_median_unavailable = 0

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

            total_numeric_features += report[
                "numeric_feature_count"
            ]

            total_median_matches += report[
                "median_matches"
            ]

            total_median_mismatches += report[
                "median_mismatches"
            ]

            total_median_unavailable += report[
                "median_unavailable"
            ]

            results[model_name] = {
                "status": report["status"],
                "training_rows": report["training_rows"],
                "numeric_feature_count": report[
                    "numeric_feature_count"
                ],
                "median_matches": report[
                    "median_matches"
                ],
                "median_mismatches": report[
                    "median_mismatches"
                ],
                "median_unavailable": report[
                    "median_unavailable"
                ],
                "report": config["output"],
            }

            combined_statistics[model_name] = report[
                "feature_statistics"
            ]

        except Exception as error:

            failed += 1

            results[model_name] = {
                "status": "FAILED",
                "error": str(error),
            }

            print(f"\nERROR: {error}")

            traceback.print_exc()

    if failed > 0 or total_numeric_features != 38:

        overall_status = "FAILED"

    elif review_required > 0:

        overall_status = "REVIEW_REQUIRED"

    else:

        overall_status = "SUCCESS"

    summary = {
        "project": "NutriCare AI",
        "step": 48,
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "total_models": 3,
        "models_passed": passed,
        "models_requiring_review": review_required,
        "models_failed": failed,
        "expected_numeric_features": 38,
        "total_numeric_features": total_numeric_features,
        "total_median_matches": total_median_matches,
        "total_median_mismatches": total_median_mismatches,
        "total_median_unavailable": total_median_unavailable,
        "model_results": results,
        "numeric_statistics_status": overall_status,
        "feature_units_verified": False,
        "acceptable_ranges_verified": False,
        "exact_training_provenance_verified": False,
        "historical_formulas_verified": False,
        "validation_dataset_used": False,
        "test_dataset_used": False,
        "model_retraining": False,
        "model_files_modified": False,
        "clinical_use_allowed": False,
    }

    save_json(
        {
            "project": "NutriCare AI",
            "status": overall_status,
            "total_numeric_features": total_numeric_features,
            "models": combined_statistics,
        },
        "numeric_feature_statistics.json",
    )

    save_json(
        summary,
        "numeric_statistics_summary.json",
    )

    print("\n" + "=" * 65)
    print("FINAL NUMERIC STATISTICS SUMMARY")
    print("=" * 65)

    print(f"Models passed: {passed}")
    print(f"Models requiring review: {review_required}")
    print(f"Models failed: {failed}")
    print(f"Total numeric features: {total_numeric_features}")
    print(f"Median matches: {total_median_matches}")
    print(f"Median mismatches: {total_median_mismatches}")
    print(f"Median unavailable: {total_median_unavailable}")

    print("\nValidation dataset used: False")
    print("Test dataset used: False")
    print("Model retraining: False")
    print("Clinical use allowed: False")

    print(f"\nSTEP 48 STATUS: {overall_status}")

    if overall_status == "SUCCESS":

        print("NEXT STEP: OUTPUT LABEL VERIFICATION")

    else:

        print("Review statistics before proceeding.")

    print("=" * 65)

    if overall_status != "SUCCESS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
