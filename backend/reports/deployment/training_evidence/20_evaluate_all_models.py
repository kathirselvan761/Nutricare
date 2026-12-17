
from pathlib import Path
import json
import joblib
import numpy as np
import pandas as pd

from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    average_precision_score,
    mean_absolute_error,
    mean_squared_error,
    r2_score,
    confusion_matrix,
    classification_report
)

# =====================================================
# NUTRICARE AI
# STEP 10 - FINAL MODEL TEST EVALUATION
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

SPLIT_DIR = BASE_DIR / "data" / "splits"
MODEL_DIR = BASE_DIR / "models"
REPORT_DIR = BASE_DIR / "reports" / "evaluation"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

summary_records = []

print("=" * 65)
print("NUTRICARE AI - FINAL MODEL TEST EVALUATION")
print("=" * 65)

# =====================================================
# 1. MODEL CONFIGURATION
# =====================================================

configs = [
    {
        "name": "model1_food",
        "filename": "food_recommendation_model.joblib",
        "target": "ordered",
        "task": "binary"
    },
    {
        "name": "model2_compliance",
        "filename": "dietary_compliance_model.joblib",
        "target": "next_week_compliance",
        "task": "regression"
    },
    {
        "name": "model3_health",
        "filename": "health_trend_model.joblib",
        "target": "next_quarter_health_trend",
        "task": "multiclass"
    }
]

# =====================================================
# 2. LOAD MASTER USER ALLOCATION
# =====================================================

allocation = pd.read_csv(
    SPLIT_DIR / "master_user_split.csv",
    dtype={"user_id": "string"}
)

if allocation["user_id"].duplicated().any():
    raise ValueError("Duplicate master user IDs")

if allocation["user_id"].isna().any():
    raise ValueError("Missing master user IDs")

test_users = set(
    allocation.loc[
        allocation["split"].eq("test"),
        "user_id"
    ]
)

train_users = set(
    allocation.loc[
        allocation["split"].eq("train"),
        "user_id"
    ]
)

validation_users = set(
    allocation.loc[
        allocation["split"].eq("validation"),
        "user_id"
    ]
)

assert not test_users.intersection(train_users)
assert not test_users.intersection(validation_users)
assert not train_users.intersection(validation_users)

print("\nMASTER USER VERIFICATION")
print("Training users:", len(train_users))
print("Validation users:", len(validation_users))
print("Test users:", len(test_users))
print("User overlap: 0")

# =====================================================
# 3. STANDARDIZE MODEL INPUTS
# =====================================================

def prepare_features(df, metadata, task):

    features = metadata["feature_columns"]

    missing = [
        col for col in features
        if col not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing input features: {missing}"
        )

    X = df[features].copy()

    if task == "regression":

        numeric = features
        categorical = []

    else:

        numeric = metadata.get(
            "numeric_features", []
        )

        categorical = metadata.get(
            "categorical_features", []
        )

    for col in numeric:

        X[col] = pd.to_numeric(
            X[col],
            errors="coerce"
        ).replace(
            [np.inf, -np.inf],
            np.nan
        )

    for col in categorical:

        X[col] = (
            X[col]
            .astype("string")
            .str.strip()
            .str.lower()
            .replace("", pd.NA)
            .fillna("unknown")
            .astype(str)
        )

    return X

# =====================================================
# 4. CLASSIFICATION METRICS
# =====================================================

def classification_metrics(
    actual, predicted, average, labels
):

    return {
        "accuracy": float(
            accuracy_score(actual, predicted)
        ),

        "balanced_accuracy": float(
            balanced_accuracy_score(
                actual, predicted
            )
        ),

        "precision": float(
            precision_score(
                actual,
                predicted,
                average=average,
                labels=labels,
                zero_division=0
            )
        ),

        "recall": float(
            recall_score(
                actual,
                predicted,
                average=average,
                labels=labels,
                zero_division=0
            )
        ),

        "f1_score": float(
            f1_score(
                actual,
                predicted,
                average=average,
                labels=labels,
                zero_division=0
            )
        )
    }

# =====================================================
# 5. REGRESSION METRICS
# =====================================================

def regression_metrics(actual, predicted):

    predicted = np.clip(predicted, 0, 1)

    mae = mean_absolute_error(
        actual, predicted
    )

    return {
        "mae": float(mae),

        "rmse": float(
            np.sqrt(
                mean_squared_error(
                    actual, predicted
                )
            )
        ),

        "r2": float(
            r2_score(actual, predicted)
        ),

        "mae_percentage_points": float(
            mae * 100
        )
    }

# =====================================================
# 6. SAVE CLASSIFICATION REPORTS
# =====================================================

def save_classification_reports(
    actual, predicted, labels, output_dir
):

    report = classification_report(
        actual,
        predicted,
        labels=labels,
        output_dict=True,
        zero_division=0
    )

    pd.DataFrame(report).transpose().to_csv(
        output_dir / "classification_report.csv"
    )

    matrix = confusion_matrix(
        actual,
        predicted,
        labels=labels
    )

    pd.DataFrame(
        matrix,
        index=[
            f"actual_{label}"
            for label in labels
        ],
        columns=[
            f"predicted_{label}"
            for label in labels
        ]
    ).to_csv(
        output_dir / "confusion_matrix.csv"
    )

# =====================================================
# 7. EVALUATE ALL THREE MODELS
# =====================================================

for config in configs:

    name = config["name"]
    task = config["task"]
    target = config["target"]

    print("\n" + "=" * 65)
    print("EVALUATING:", name.upper())
    print("=" * 65)

    output_dir = REPORT_DIR / name
    output_dir.mkdir(
        parents=True, exist_ok=True
    )

    model_path = (
        MODEL_DIR / name / config["filename"]
    )

    metadata_path = (
        MODEL_DIR / name / "model_metadata.json"
    )

    # Load only locally generated trusted models

    model = joblib.load(model_path)

    with open(
        metadata_path,
        "r",
        encoding="utf-8"
    ) as file:

        metadata = json.load(file)

    # Load held-out test dataset

    test_df = pd.read_csv(
        SPLIT_DIR / name / "test.csv",
        dtype={"user_id": "string"},
        low_memory=False
    )

    if test_df.empty:
        raise ValueError(
            f"{name}: Empty test dataset"
        )

    if test_df["user_id"].isna().any():
        raise ValueError(
            f"{name}: Missing test user IDs"
        )

    actual_test_users = set(
        test_df["user_id"]
    )

    if not actual_test_users.issubset(
        test_users
    ):
        raise ValueError(
            f"{name}: Invalid test user allocation"
        )

    if test_df[target].isna().any():
        raise ValueError(
            f"{name}: Missing target values"
        )

    print("Algorithm:", metadata["model_name"])
    print("Test rows:", len(test_df))
    print("Unique test users:", len(actual_test_users))
    print("User leakage validation: SUCCESS")

    X_test = prepare_features(
        test_df, metadata, task
    )

    # Load training target only for baseline

    train_target = pd.read_csv(
        SPLIT_DIR / name / "train.csv",
        usecols=[target]
    )[target]

    if train_target.isna().any():
        raise ValueError(
            f"{name}: Missing training targets"
        )

    # =================================================
    # 8. MODEL 1 - FOOD RECOMMENDATION
    # =================================================

    if task == "binary":

        y_test = pd.to_numeric(
            test_df[target],
            errors="raise"
        )

        train_target = pd.to_numeric(
            train_target,
            errors="raise"
        )

        if set(y_test.unique()) != {0, 1}:
            raise ValueError(
                "Invalid binary test classes"
            )

        if set(train_target.unique()) != {0, 1}:
            raise ValueError(
                "Invalid binary training classes"
            )

        y_test = y_test.astype(int)

        predictions = model.predict(X_test)

        positive_index = list(
            model.classes_
        ).index(1)

        scores = model.predict_proba(
            X_test
        )[:, positive_index]

        metrics = classification_metrics(
            y_test,
            predictions,
            average="binary",
            labels=[0, 1]
        )

        metrics["roc_auc"] = float(
            roc_auc_score(y_test, scores)
        )

        metrics["average_precision"] = float(
            average_precision_score(
                y_test, scores
            )
        )

        # Constant probability baseline
        # estimated from training data only

        baseline_scores = np.full(
            len(y_test),
            train_target.mean()
        )

        baseline_value = float(
            average_precision_score(
                y_test,
                baseline_scores
            )
        )

        selected_metric = "average_precision"

        model_value = metrics[selected_metric]

        passed = model_value > baseline_value

        save_classification_reports(
            y_test,
            predictions,
            [0, 1],
            output_dir
        )

        prediction_df = pd.DataFrame({
            "user_id": test_df["user_id"],
            "dish_name": test_df["dish_name"],
            "actual_ordered": y_test,
            "predicted_ordered": predictions,
            "preference_score": scores
        })

        metrics["baseline_average_precision"] = (
            baseline_value
        )

    # =================================================
    # 9. MODEL 2 - DIETARY COMPLIANCE
    # =================================================

    elif task == "regression":

        y_test = pd.to_numeric(
            test_df[target],
            errors="raise"
        )

        train_target = pd.to_numeric(
            train_target,
            errors="raise"
        )

        if not y_test.between(0, 1).all():
            raise ValueError(
                "Invalid compliance targets"
            )

        if not train_target.between(0, 1).all():
            raise ValueError(
                "Invalid training compliance targets"
            )

        current_compliance = pd.to_numeric(
            test_df["health_compliance_rate"],
            errors="raise"
        )

        if not current_compliance.between(
            0, 1
        ).all():

            raise ValueError(
                "Invalid current compliance"
            )

        predictions = np.clip(
            model.predict(X_test),
            0,
            1
        )

        metrics = regression_metrics(
            y_test,
            predictions
        )

        # Mean baseline from training targets

        dummy_predictions = np.full(
            len(y_test),
            train_target.mean()
        )

        dummy_mae = mean_absolute_error(
            y_test,
            dummy_predictions
        )

        # Current-week persistence baseline

        persistence_mae = mean_absolute_error(
            y_test,
            current_compliance
        )

        baseline_value = float(
            min(dummy_mae, persistence_mae)
        )

        selected_metric = "mae"

        model_value = metrics[selected_metric]

        passed = model_value < baseline_value

        metrics["dummy_baseline_mae"] = float(
            dummy_mae
        )

        metrics["persistence_baseline_mae"] = float(
            persistence_mae
        )

        prediction_df = pd.DataFrame({
            "user_id": test_df["user_id"],
            "current_compliance": current_compliance,
            "actual_next_week": y_test,
            "predicted_next_week": predictions,
            "absolute_error": np.abs(
                y_test - predictions
            )
        })

    # =================================================
    # 10. MODEL 3 - HEALTH TREND
    # =================================================

    else:

        labels = [
            "improving",
            "stable",
            "declining"
        ]

        y_test = (
            test_df[target]
            .astype(str)
            .str.strip()
            .str.lower()
        )

        train_target = (
            train_target
            .astype(str)
            .str.strip()
            .str.lower()
        )

        if set(y_test.unique()) != set(labels):
            raise ValueError(
                "Invalid health test classes"
            )

        if set(train_target.unique()) != set(labels):
            raise ValueError(
                "Invalid health training classes"
            )

        predictions = model.predict(X_test)

        metrics = classification_metrics(
            y_test,
            predictions,
            average="macro",
            labels=labels
        )

        metrics["macro_f1"] = metrics["f1_score"]

        # Majority-class baseline

        majority_class = (
            train_target.mode().iloc[0]
        )

        dummy_predictions = np.full(
            len(y_test),
            majority_class
        )

        dummy_f1 = f1_score(
            y_test,
            dummy_predictions,
            labels=labels,
            average="macro",
            zero_division=0
        )

        # Current-quarter persistence baseline

        persistence_predictions = (
            test_df["health_trend"]
            .astype(str)
            .str.strip()
            .str.lower()
        )

        if not persistence_predictions.isin(
            labels
        ).all():

            raise ValueError(
                "Invalid current health trend"
            )

        persistence_f1 = f1_score(
            y_test,
            persistence_predictions,
            labels=labels,
            average="macro",
            zero_division=0
        )

        baseline_value = float(
            max(dummy_f1, persistence_f1)
        )

        selected_metric = "macro_f1"

        model_value = metrics[selected_metric]

        passed = model_value > baseline_value

        metrics["dummy_baseline_macro_f1"] = (
            float(dummy_f1)
        )

        metrics["persistence_baseline_macro_f1"] = (
            float(persistence_f1)
        )

        save_classification_reports(
            y_test,
            predictions,
            labels,
            output_dir
        )

        prediction_df = pd.DataFrame({
            "user_id": test_df["user_id"],
            "current_health_trend":
                persistence_predictions,
            "actual_next_quarter": y_test,
            "predicted_next_quarter": predictions
        })

        scores = model.predict_proba(X_test)

        for index, label in enumerate(
            model.classes_
        ):

            prediction_df[
                f"score_{label}"
            ] = scores[:, index]

    # =================================================
    # 11. SAVE TEST PREDICTIONS
    # =================================================

    prediction_df.to_csv(
        output_dir / "test_predictions.csv",
        index=False
    )

    prediction_df.head(20).to_csv(
        output_dir / "sample_predictions.csv",
        index=False
    )

    # =================================================
    # 12. SAVE EVALUATION METRICS
    # =================================================

    metrics["model"] = name

    metrics["algorithm"] = (
        metadata["model_name"]
    )

    metrics["test_rows"] = len(test_df)

    metrics["unique_test_users"] = len(
        actual_test_users
    )

    metrics["outperformed_baseline"] = bool(
        passed
    )

    metrics["is_synthetic"] = True
    metrics["clinical_validation"] = False
    metrics["deployment_ready"] = False

    with open(
        output_dir / "test_metrics.json",
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            metrics,
            file,
            indent=4
        )

    pd.DataFrame([metrics]).to_csv(
        output_dir / "test_metrics.csv",
        index=False
    )

    # =================================================
    # 13. COLLECT FINAL SUMMARY
    # =================================================

    summary_records.append({
        "model": name,
        "algorithm": metadata["model_name"],
        "test_rows": len(test_df),
        "test_users": len(actual_test_users),
        "selection_metric": selected_metric,
        "test_score": model_value,
        "baseline_score": baseline_value,
        "baseline_passed": bool(passed),
        "deployment_ready": False
    })

    print("\nTEST EVALUATION METRICS")

    for key, value in metrics.items():

        if isinstance(value, float):
            print(f"{key}: {value:.4f}")

        else:
            print(f"{key}: {value}")

    print("\nBaseline passed:", passed)

    print(
        "Reports saved:",
        output_dir
    )

    if not passed:

        print(
            "WARNING: Model did not outperform "
            "the strongest baseline."
        )

    print(
        f"{name.upper()} EVALUATION COMPLETED"
    )

    del model
    del test_df
    del X_test
    del prediction_df

# =====================================================
# 14. SAVE ALL MODEL SUMMARY
# =====================================================

summary_df = pd.DataFrame(
    summary_records
)

summary_df.to_csv(
    REPORT_DIR / "final_model_evaluation.csv",
    index=False
)

summary_df.to_json(
    REPORT_DIR / "final_model_evaluation.json",
    orient="records",
    indent=4
)

# =====================================================
# 15. FINAL OUTPUT
# =====================================================

print("\n" + "=" * 65)
print("FINAL ALL MODEL EVALUATION SUMMARY")
print("=" * 65)

print(
    summary_df.round(4).to_string(
        index=False
    )
)

print("\nTotal models evaluated:", len(summary_df))

print(
    "Models outperforming baselines:",
    int(summary_df["baseline_passed"].sum())
)

print(
    "Models requiring baseline improvement:",
    int((~summary_df["baseline_passed"]).sum())
)

print("Clinical validation: PENDING")
print("Deployment readiness: NOT APPROVED")

print("\nReports saved in:", REPORT_DIR)

print("\n" + "=" * 65)
print("ALL THREE MODEL TEST EVALUATION COMPLETED")
print("=" * 65)
