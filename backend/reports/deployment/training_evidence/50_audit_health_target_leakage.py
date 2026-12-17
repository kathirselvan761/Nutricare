
# ================================================================
# NUTRICARE AI
# STEP 50 - HEALTH TREND TARGET LEAKAGE AUDIT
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

FEATURE_DIR = BASE_DIR / "data" / "features"

SPLIT_DIR = (
    BASE_DIR / "data" / "splits" / "model3_health"
)

MODEL_DIR = (
    BASE_DIR / "models" / "optimized" / "model3_health"
)

REPORT_DIR = (
    BASE_DIR
    / "reports"
    / "deployment"
    / "model_validation"
)

REPORT_DIR.mkdir(parents=True, exist_ok=True)

RESOLVED_FILE = (
    FEATURE_DIR / "health_outcomes_resolved.csv"
)

FEATURE_FILE = (
    FEATURE_DIR / "model3_health_features.csv"
)

TRAIN_FILE = SPLIT_DIR / "train.csv"
VALIDATION_FILE = SPLIT_DIR / "validation.csv"
TEST_FILE = SPLIT_DIR / "test.csv"

MODEL_FILE = MODEL_DIR / "health_trend_model.joblib"

METADATA_FILE = MODEL_DIR / "model_metadata.json"

CURRENT_TREND = "health_trend"

TARGET = "next_quarter_health_trend"

KEYS = ["user_id", "quarter_index"]

VALID_LABELS = {
    "declining",
    "improving",
    "stable",
}

EXPECTED_FEATURES = [
    "current_bmi",
    "bmi_change",
    "condition_severity_change",
    "nutritional_gap_score",
    "compliance_rate",
    "compliance_improvement",
    "previous_quarter_bmi",
    "previous_quarter_compliance",
    "quarterly_bmi_difference",
    "quarterly_compliance_difference",
    "bmi_rolling_2quarters",
    "compliance_rolling_2quarters",
    "quarter",
    "health_trend",
]

HISTORICAL_FEATURES = [
    "previous_quarter_bmi",
    "previous_quarter_compliance",
    "quarterly_bmi_difference",
    "quarterly_compliance_difference",
    "bmi_rolling_2quarters",
    "compliance_rolling_2quarters",
]

CHECKS = []


# ================================================================
# 2. UTILITIES
# ================================================================

def sha256_file(path):

    digest = hashlib.sha256()

    with open(path, "rb") as file:

        for block in iter(
            lambda: file.read(1024 * 1024),
            b"",
        ):
            digest.update(block)

    return digest.hexdigest()


def save_json(filename, data):

    path = REPORT_DIR / filename

    with open(path, "w", encoding="utf-8") as file:

        json.dump(
            data,
            file,
            indent=4,
            ensure_ascii=False,
            allow_nan=False,
        )

    print(f"Report saved: {path}")


def check(name, condition, details=None):

    status = "PASS" if bool(condition) else "FAIL"

    CHECKS.append({
        "check": name,
        "status": status,
        "details": details,
    })

    print(f"{name}: {status}")

    if details is not None:
        print(f"  Details: {details}")


def require(condition, message):

    if not condition:
        raise ValueError(message)


def read_csv(path, columns=None):

    require(
        path.is_file(),
        f"Missing file: {path}",
    )

    return pd.read_csv(
        path,
        usecols=columns,
        dtype={"user_id": "string"},
        low_memory=False,
    )


def verify_columns(df, columns, name):

    missing = [
        col for col in columns
        if col not in df.columns
    ]

    require(
        not missing,
        f"{name}: missing columns {missing}",
    )


def numeric_mismatches(left, right):

    a = pd.to_numeric(
        left,
        errors="raise",
    ).to_numpy(dtype=float)

    b = pd.to_numeric(
        right,
        errors="raise",
    ).to_numpy(dtype=float)

    matches = np.isclose(
        a,
        b,
        rtol=1e-8,
        atol=1e-10,
        equal_nan=True,
    )

    return int((~matches).sum())


def text_mismatches(left, right):

    a = left.astype("string")
    b = right.astype("string")

    matches = (
        a.eq(b).fillna(False)
        | (a.isna() & b.isna())
    )

    return int((~matches).sum())


# ================================================================
# 3. VERIFY MODEL INPUTS
# ================================================================

def audit_model():

    print("\n" + "=" * 65)
    print("MODEL FEATURE LEAKAGE CHECK")
    print("=" * 65)

    with open(
        METADATA_FILE,
        encoding="utf-8",
    ) as file:

        metadata = json.load(file)

    # Load only trusted local model files.
    model = joblib.load(MODEL_FILE)

    features = metadata["feature_columns"]

    fitted_features = list(
        getattr(model, "feature_names_in_", [])
    )

    check(
        "Expected feature count",
        len(features) == 14,
        len(features),
    )

    check(
        "Exact expected feature order",
        features == EXPECTED_FEATURES,
    )

    check(
        "Fitted model feature alignment",
        fitted_features == features,
    )

    check(
        "Target metadata alignment",
        metadata.get("target") == TARGET
        and metadata.get("target_column") == TARGET,
    )

    blocked = {
        "user_id",
        TARGET,
        "is_synthetic",
        "data_source",
        "target_quarter_index",
        "target_quarter_start",
    }

    invalid_features = [
        col for col in features
        if col in blocked
        or col.lower().startswith(
            ("next_", "future_", "target_")
        )
    ]

    check(
        "Direct future target exclusion",
        not invalid_features,
        invalid_features,
    )

    check(
        "Current health trend input present",
        CURRENT_TREND in features,
    )

    check(
        "Synthetic model provenance",
        metadata.get("is_synthetic") is True,
    )

    return metadata, features


# ================================================================
# 4. LOAD RESOLVED HEALTH OUTCOMES
# ================================================================

def load_resolved_health():

    print("\n" + "=" * 65)
    print("RESOLVED HEALTH DATASET")
    print("=" * 65)

    df = read_csv(RESOLVED_FILE)

    required = [
        "user_id",
        "year",
        "quarter",
        "quarter_index",
        "quarter_start",
        CURRENT_TREND,
        "current_bmi",
        "bmi_change",
        "condition_severity_change",
        "nutritional_gap_score",
        "compliance_rate",
        "compliance_improvement",
    ]

    verify_columns(
        df,
        required,
        "Resolved dataset",
    )

    require(
        not df.empty,
        "Resolved dataset is empty",
    )

    print("Resolved rows:", len(df))

    print(
        "Resolved users:",
        df["user_id"].nunique(),
    )

    check(
        "Resolved user IDs available",
        df["user_id"].notna().all()
        and df["user_id"].str.strip().ne("").all(),
    )

    duplicate_count = int(
        df.duplicated(KEYS).sum()
    )

    check(
        "Resolved user-quarter uniqueness",
        duplicate_count == 0,
        duplicate_count,
    )

    require(
        duplicate_count == 0,
        "Cannot reconstruct ambiguous quarters",
    )

    check(
        "Resolved health labels valid",
        df[CURRENT_TREND].isin(
            VALID_LABELS
        ).all(),
    )

    check(
        "Calendar quarter values valid",
        df["quarter"].isin([1, 2, 3, 4]).all(),
    )

    expected_index = (
        df["year"] * 4
        + df["quarter"] - 1
    )

    check(
        "Quarter index formula",
        df["quarter_index"].eq(
            expected_index
        ).all(),
    )

    expected_dates = pd.to_datetime({
        "year": df["year"],
        "month": (df["quarter"] - 1) * 3 + 1,
        "day": 1,
    })

    actual_dates = pd.to_datetime(
        df["quarter_start"],
        errors="coerce",
    )

    check(
        "Quarter start date alignment",
        actual_dates.notna().all()
        and actual_dates.eq(expected_dates).all(),
    )

    return df


# ================================================================
# 5. INDEPENDENT TEMPORAL RECONSTRUCTION
# ================================================================

def reconstruct_features(resolved):

    print("\n" + "=" * 65)
    print("INDEPENDENT TEMPORAL RECONSTRUCTION")
    print("=" * 65)

    df = resolved.sort_values(
        KEYS
    ).reset_index(drop=True).copy()

    # Use keyed joins instead of the original shift()
    # implementation to independently verify alignment.

    future = resolved[[
        "user_id",
        "quarter_index",
        "quarter_start",
        CURRENT_TREND,
    ]].copy()

    future["target_quarter_index"] = (
        future["quarter_index"]
    )

    future["quarter_index"] -= 1

    future = future.rename(columns={
        CURRENT_TREND: TARGET,
        "quarter_start": "target_quarter_start",
    })

    df = df.merge(
        future,
        on=KEYS,
        how="left",
        validate="one_to_one",
    )

    previous = resolved[[
        "user_id",
        "quarter_index",
        "current_bmi",
        "compliance_rate",
    ]].copy()

    previous["quarter_index"] += 1

    previous = previous.rename(columns={
        "current_bmi": "previous_quarter_bmi",
        "compliance_rate": (
            "previous_quarter_compliance"
        ),
    })

    df = df.merge(
        previous,
        on=KEYS,
        how="left",
        validate="one_to_one",
    )

    df["quarterly_bmi_difference"] = (
        df["current_bmi"]
        - df["previous_quarter_bmi"]
    )

    df["quarterly_compliance_difference"] = (
        df["compliance_rate"]
        - df["previous_quarter_compliance"]
    )

    df["bmi_rolling_2quarters"] = (
        df["current_bmi"]
        + df["previous_quarter_bmi"]
    ) / 2

    df["compliance_rolling_2quarters"] = (
        df["compliance_rate"]
        + df["previous_quarter_compliance"]
    ) / 2

    df = df.loc[
        df[TARGET].notna()
    ].copy()

    check(
        "Reconstructed consecutive target rows",
        not df.empty,
        len(df),
    )

    check(
        "Reconstructed target quarter gap",
        (
            df["target_quarter_index"]
            - df["quarter_index"]
        ).eq(1).all(),
    )

    return df


# ================================================================
# 6. COMPARE SAVED DATA AGAINST RECONSTRUCTION
# ================================================================

def compare_datasets(
    actual,
    expected,
    name,
    features,
    require_complete=False,
):

    print("\n" + "=" * 65)
    print(f"DATASET AUDIT: {name.upper()}")
    print("=" * 65)

    required = list(dict.fromkeys(
        KEYS
        + features
        + [
            "year",
            "quarter_start",
            "target_quarter_index",
            "target_quarter_start",
            TARGET,
        ]
    ))

    verify_columns(actual, required, name)

    verify_columns(expected, required, "Expected")

    require(
        not actual.empty,
        f"{name} is empty",
    )

    print("Rows:", len(actual))

    check(
        f"{name}: unique user-quarter keys",
        not actual.duplicated(KEYS).any(),
    )

    require(
        not actual.duplicated(KEYS).any(),
        f"{name}: duplicate keys",
    )

    check(
        f"{name}: valid user IDs",
        actual["user_id"].notna().all()
        and actual["user_id"].str.strip().ne("").all(),
    )

    check(
        f"{name}: target exactly one quarter ahead",
        (
            actual["target_quarter_index"]
            - actual["quarter_index"]
        ).eq(1).all(),
    )

    check(
        f"{name}: valid current labels",
        actual[CURRENT_TREND].isin(
            VALID_LABELS
        ).all(),
    )

    check(
        f"{name}: valid target labels",
        actual[TARGET].isin(
            VALID_LABELS
        ).all(),
    )

    actual_start = pd.to_datetime(
        actual["quarter_start"],
        errors="coerce",
    )

    target_start = pd.to_datetime(
        actual["target_quarter_start"],
        errors="coerce",
    )

    check(
        f"{name}: future target dates",
        actual_start.notna().all()
        and target_start.notna().all()
        and target_start.eq(
            actual_start + pd.DateOffset(months=3)
        ).all(),
    )

    merged = actual[required].merge(
        expected[required],
        on=KEYS,
        how="left",
        suffixes=("_actual", "_expected"),
        indicator=True,
        validate="one_to_one",
    )

    unmatched = int(
        merged["_merge"].ne("both").sum()
    )

    check(
        f"{name}: source quarter matching",
        unmatched == 0,
        unmatched,
    )

    if require_complete:

        check(
            f"{name}: complete reconstructed coverage",
            len(actual) == len(expected)
            and unmatched == 0,
            {
                "actual_rows": len(actual),
                "expected_rows": len(expected),
            },
        )

    matched = merged.loc[
        merged["_merge"].eq("both")
    ].copy()

    require(
        not matched.empty,
        f"{name}: no matching source rows",
    )

    comparisons = {}

    for column in required:

        if column in KEYS:
            continue

        left = matched[f"{column}_actual"]

        right = matched[f"{column}_expected"]

        if column in [
            CURRENT_TREND,
            TARGET,
        ]:

            mismatches = text_mismatches(
                left,
                right,
            )

        elif column in [
            "quarter_start",
            "target_quarter_start",
        ]:

            a = pd.to_datetime(
                left,
                errors="coerce",
            )

            b = pd.to_datetime(
                right,
                errors="coerce",
            )

            mismatches = int(
                (
                    a.isna()
                    | b.isna()
                    | a.ne(b)
                ).sum()
            )

        else:

            mismatches = numeric_mismatches(
                left,
                right,
            )

        comparisons[column] = {
            "rows_compared": len(matched),
            "mismatches": mismatches,
            "status": (
                "PASS"
                if mismatches == 0
                else "FAIL"
            ),
        }

        check(
            f"{name}: {column} alignment",
            mismatches == 0,
            mismatches,
        )

    return {
        "dataset": name,
        "rows": len(actual),
        "unique_users": int(
            actual["user_id"].nunique()
        ),
        "unmatched_source_rows": unmatched,
        "column_comparisons": comparisons,
    }


# ================================================================
# 7. USER-LEVEL SPLIT ISOLATION
# ================================================================

def audit_split_isolation(train, validation, test):

    print("\n" + "=" * 65)
    print("USER-LEVEL SPLIT ISOLATION")
    print("=" * 65)

    users = {
        "train": set(
            train["user_id"].dropna()
        ),
        "validation": set(
            validation["user_id"].dropna()
        ),
        "test": set(
            test["user_id"].dropna()
        ),
    }

    overlaps = {
        "train_validation": len(
            users["train"] & users["validation"]
        ),
        "train_test": len(
            users["train"] & users["test"]
        ),
        "validation_test": len(
            users["validation"] & users["test"]
        ),
    }

    for name, count in overlaps.items():

        check(
            f"User overlap: {name}",
            count == 0,
            count,
        )

    return {
        "training_users": len(users["train"]),
        "validation_users": len(
            users["validation"]
        ),
        "test_users": len(users["test"]),
        "user_overlaps": overlaps,
        "test_target_labels_read": False,
        "test_predictions_performed": False,
        "test_performance_evaluated": False,
    }


# ================================================================
# 8. SPLIT COVERAGE VERIFICATION
# ================================================================

def audit_split_coverage(
    train,
    validation,
    test,
    full_features,
):

    print("\n" + "=" * 65)
    print("SPLIT COVERAGE VERIFICATION")
    print("=" * 65)

    combined_keys = pd.concat([
        train[KEYS],
        validation[KEYS],
        test[KEYS],
    ], ignore_index=True)

    check(
        "No duplicate keys across splits",
        not combined_keys.duplicated(KEYS).any(),
    )

    actual_keys = set(
        combined_keys.itertuples(
            index=False,
            name=None,
        )
    )

    expected_keys = set(
        full_features[KEYS].itertuples(
            index=False,
            name=None,
        )
    )

    missing = len(
        expected_keys - actual_keys
    )

    unexpected = len(
        actual_keys - expected_keys
    )

    check(
        "All feature rows represented in splits",
        missing == 0,
        missing,
    )

    check(
        "No unexpected split rows",
        unexpected == 0,
        unexpected,
    )

    return {
        "combined_split_rows": len(combined_keys),
        "full_feature_rows": len(full_features),
        "missing_keys": missing,
        "unexpected_keys": unexpected,
    }


# ================================================================
# 9. TRAINING CLASS DISTRIBUTION
# ================================================================

def audit_training_distribution(train):

    print("\n" + "=" * 65)
    print("TRAINING CLASS DISTRIBUTION")
    print("=" * 65)

    distribution = {}

    for label in sorted(VALID_LABELS):

        count = int(
            train[TARGET].eq(label).sum()
        )

        percentage = count / len(train) * 100

        distribution[label] = {
            "count": count,
            "percentage": percentage,
        }

        print(
            f"{label}: {count:,} "
            f"({percentage:.4f}%)"
        )

    transition = pd.crosstab(
        train[CURRENT_TREND],
        train[TARGET],
    )

    print("\nCURRENT VS NEXT QUARTER")

    print(transition.to_string())

    same_label_rate = float(
        train[CURRENT_TREND].eq(
            train[TARGET]
        ).mean()
    )

    print(
        "\nCurrent/next label agreement:",
        f"{same_label_rate * 100:.4f}%",
    )

    return {
        "target_distribution": distribution,
        "current_next_label_agreement": (
            same_label_rate
        ),
        "transition_counts": {
            str(current): {
                str(future): int(value)
                for future, value in row.items()
            }
            for current, row in (
                transition.to_dict(
                    orient="index"
                ).items()
            )
        },
        "severe_class_imbalance_warning": (
            min(
                item["percentage"]
                for item in distribution.values()
            ) < 1.0
        ),
        "agreement_alone_proves_leakage": False,
    }


# ================================================================
# 10. FEATURE AVAILABILITY AUDIT
# ================================================================

def feature_availability():

    return {
        "prediction_cutoff": (
            "After current-quarter data has been "
            "completed and made available."
        ),
        "future_prediction_period": (
            "Immediately following calendar quarter."
        ),
        "current_health_trend": {
            "required": True,
            "temporal_alignment": (
                "Current-quarter label"
            ),
            "real_patient_availability_verified": False,
            "upstream_generation_formula_verified": False,
        },
        "current_quarter_features": [
            "current_bmi",
            "bmi_change",
            "condition_severity_change",
            "nutritional_gap_score",
            "compliance_rate",
            "compliance_improvement",
            "health_trend",
            "quarter",
        ],
        "historical_features": HISTORICAL_FEATURES,
        "historical_missing_policy": (
            "Use missing values when the immediately "
            "previous quarter is unavailable. "
            "Do not substitute zero or future values."
        ),
        "required_backend_controls": [
            "Use only completed-quarter observations.",
            "Check feature observation timestamps.",
            "Check feature availability timestamps.",
            "Reject future-quarter information.",
            "Do not fabricate current health trend.",
            "Do not use model predictions as observed "
            "health labels without separate validation.",
            "Keep clinical predictions disabled.",
        ],
        "upstream_feature_generation_verified": False,
        "production_inference_availability_verified": False,
        "full_leakage_clearance": False,
    }


# ================================================================
# 11. MAIN AUDIT
# ================================================================

def main():

    print("=" * 65)
    print("NUTRICARE AI - STEP 50")
    print("HEALTH TREND TARGET LEAKAGE AUDIT")
    print("=" * 65)

    protected_files = [
        RESOLVED_FILE,
        FEATURE_FILE,
        TRAIN_FILE,
        VALIDATION_FILE,
        TEST_FILE,
        MODEL_FILE,
        METADATA_FILE,
    ]

    original_hashes = {
        str(path.relative_to(BASE_DIR)): (
            sha256_file(path)
        )
        for path in protected_files
    }

    metadata, features = audit_model()

    resolved = load_resolved_health()

    expected = reconstruct_features(resolved)

    full_features = read_csv(FEATURE_FILE)

    train = read_csv(TRAIN_FILE)

    validation = read_csv(VALIDATION_FILE)

    # Read test identity/time keys only.
    # No test labels or model predictions are evaluated.

    test = read_csv(
        TEST_FILE,
        columns=KEYS,
    )

    check(
        "Training row count matches metadata",
        len(train) == metadata["training_rows"],
        len(train),
    )

    check(
        "Validation row count matches metadata",
        len(validation) == metadata["validation_rows"],
        len(validation),
    )

    full_audit = compare_datasets(
        full_features,
        expected,
        "full_feature_dataset",
        features,
        require_complete=True,
    )

    train_audit = compare_datasets(
        train,
        expected,
        "training",
        features,
    )

    validation_audit = compare_datasets(
        validation,
        expected,
        "validation",
        features,
    )

    split_audit = audit_split_isolation(
        train,
        validation,
        test,
    )

    coverage = audit_split_coverage(
        train,
        validation,
        test,
        full_features,
    )

    distribution = audit_training_distribution(
        train
    )

    availability = feature_availability()

    print("\n" + "=" * 65)
    print("FILE INTEGRITY VERIFICATION")
    print("=" * 65)

    final_hashes = {
        str(path.relative_to(BASE_DIR)): (
            sha256_file(path)
        )
        for path in protected_files
    }

    unchanged = original_hashes == final_hashes

    check(
        "Protected files unchanged",
        unchanged,
    )

    passed = sum(
        item["status"] == "PASS"
        for item in CHECKS
    )

    failed = sum(
        item["status"] == "FAIL"
        for item in CHECKS
    )

    if failed == 0:

        status = (
            "PASS_DATASET_TEMPORAL_CHECKS"
            "_UPSTREAM_REVIEW_REQUIRED"
        )

        leakage_result = (
            "NO_DIRECT_OR_TESTED_TEMPORAL"
            "_LEAKAGE_DETECTED"
        )

    else:

        status = "FAILED_REVIEW_REQUIRED"

        leakage_result = (
            "TEMPORAL_OR_DATA_INTEGRITY"
            "_ISSUES_DETECTED"
        )

    report = {
        "project": "NutriCare AI",
        "step": 50,
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "status": status,
        "model": "health_trend",
        "target": TARGET,
        "current_trend_feature": CURRENT_TREND,
        "total_checks": len(CHECKS),
        "checks_passed": passed,
        "checks_failed": failed,
        "checks": CHECKS,
        "resolved_rows": len(resolved),
        "reconstructed_rows": len(expected),
        "full_feature_dataset_audit": full_audit,
        "training_dataset_audit": train_audit,
        "validation_dataset_audit": validation_audit,
        "split_isolation": split_audit,
        "split_coverage": coverage,
        "training_distribution": distribution,
        "feature_availability": availability,
        "leakage_result": leakage_result,
        "full_leakage_clearance": False,
        "upstream_source_review_required": True,
        "file_integrity": {
            "unchanged": unchanged,
            "sha256": final_hashes,
        },
        "validation_dataset_used_for_audit": True,
        "test_dataset_keys_read": True,
        "test_file_hashed": True,
        "test_target_labels_read": False,
        "test_performance_evaluated": False,
        "fresh_independent_holdout_completed": False,
        "exact_training_provenance_verified": False,
        "model_retraining": False,
        "model_predictions_performed": False,
        "model_files_modified": not unchanged,
        "clinical_use_allowed": False,
    }

    save_json(
        "health_target_leakage_audit.json",
        report,
    )

    save_json(
        "health_temporal_alignment.json",
        {
            "full_dataset": full_audit,
            "training": train_audit,
            "validation": validation_audit,
            "split_isolation": split_audit,
            "split_coverage": coverage,
        },
    )

    save_json(
        "health_feature_availability.json",
        availability,
    )

    summary = {
        "project": "NutriCare AI",
        "step": 50,
        "status": status,
        "total_checks": len(CHECKS),
        "checks_passed": passed,
        "checks_failed": failed,
        "resolved_rows": len(resolved),
        "feature_rows": len(full_features),
        "training_rows": len(train),
        "validation_rows": len(validation),
        "test_key_rows": len(test),
        "user_overlaps": (
            split_audit["user_overlaps"]
        ),
        "leakage_result": leakage_result,
        "full_leakage_clearance": False,
        "upstream_review_required": True,
        "severe_class_imbalance_warning": (
            distribution[
                "severe_class_imbalance_warning"
            ]
        ),
        "protected_files_unchanged": unchanged,
        "model_retraining": False,
        "clinical_use_allowed": False,
    }

    save_json(
        "health_leakage_audit_summary.json",
        summary,
    )

    print("\n" + "=" * 65)
    print("FINAL HEALTH LEAKAGE AUDIT SUMMARY")
    print("=" * 65)

    print("Total checks:", len(CHECKS))
    print("Checks passed:", passed)
    print("Checks failed:", failed)

    print(
        "Train-validation overlap:",
        split_audit["user_overlaps"][
            "train_validation"
        ],
    )

    print(
        "Train-test overlap:",
        split_audit["user_overlaps"][
            "train_test"
        ],
    )

    print(
        "Validation-test overlap:",
        split_audit["user_overlaps"][
            "validation_test"
        ],
    )

    print("Leakage result:", leakage_result)

    print(
        "Full leakage clearance:",
        False,
    )

    print(
        "Upstream feature review:",
        "REQUIRED",
    )

    print("Model retraining: False")
    print("Clinical use allowed: False")

    print("\nSTEP 50 STATUS:", status)

    if failed > 0:
        raise SystemExit(1)

    print(
        "NEXT: REVIEW UPSTREAM FEATURE DEFINITIONS"
    )

    print("=" * 65)


if __name__ == "__main__":

    try:

        main()

    except Exception as error:

        print("\nAUDIT EXECUTION FAILED")
        print(str(error))

        traceback.print_exc()

        save_json(
            "health_leakage_audit_summary.json",
            {
                "project": "NutriCare AI",
                "step": 50,
                "status": "EXECUTION_FAILED",
                "error": str(error),
                "completed_checks": CHECKS,
                "full_leakage_clearance": False,
                "clinical_use_allowed": False,
            },
        )

        raise SystemExit(1)
