
from pathlib import Path
import json
import gc
import hashlib

import joblib
import numpy as np
import pandas as pd

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from sklearn.metrics import (
    average_precision_score,
    roc_auc_score,
    precision_score,
    recall_score,
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    r2_score,
    classification_report,
    confusion_matrix,
    PrecisionRecallDisplay
)

# =====================================================
# NUTRICARE AI
# STEP 11.9 - FINAL OPTIMIZED MODEL EVALUATION
# CORRECTED VERSION - ALL THREE MODELS
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

SPLIT_DIR = BASE_DIR / "data" / "splits"

ORIGINAL_DIR = BASE_DIR / "models"

OPTIMIZED_DIR = ORIGINAL_DIR / "optimized"

REPORT_DIR = (
    BASE_DIR / "reports" / "optimized_evaluation"
)

REPORT_DIR.mkdir(parents=True, exist_ok=True)

HEALTH_CLASSES = [
    "declining",
    "improving",
    "stable"
]

COMPLIANCE_FEATURES = {
    "compliance_rolling_3weeks",
    "compliance_rolling_4weeks",
    "compliance_std_4weeks",
    "health_compliance_rate",
    "month",
    "previous_week_compliance",
    "week_of_year",
    "weekly_compliance_change"
}

print("=" * 70)
print("NUTRICARE AI - OPTIMIZED MODEL EVALUATION")
print("=" * 70)

print("Model retraining: NO")
print("Hyperparameter tuning: NO")
print("Fresh independent holdout: NO")
print("Dataset type: SYNTHETIC")

# =====================================================
# 1. MODEL CONFIGURATION
# =====================================================

CONFIGS = [
    {
        "id": "model1_food",
        "name": "Food Recommendation",
        "filename": "food_recommendation_model.joblib",
        "target": "ordered",
        "metric": "average_precision",
        "direction": "maximize"
    },
    {
        "id": "model2_compliance",
        "name": "Dietary Compliance",
        "filename": "dietary_compliance_model.joblib",
        "target": "next_week_compliance",
        "metric": "mae",
        "direction": "minimize"
    },
    {
        "id": "model3_health",
        "name": "Health Trend Analysis",
        "filename": "health_trend_model.joblib",
        "target": "next_quarter_health_trend",
        "metric": "macro_f1",
        "direction": "maximize"
    }
]

# =====================================================
# 2. HELPER FUNCTIONS
# =====================================================

def read_json(path):

    with open(path, encoding="utf-8") as file:
        return json.load(file)


def save_json(data, path):

    with open(path, "w", encoding="utf-8") as file:
        json.dump(
            data,
            file,
            indent=4,
            allow_nan=False
        )


def file_hash(path):

    digest = hashlib.sha256()

    with open(path, "rb") as file:

        for chunk in iter(
            lambda: file.read(1024 * 1024),
            b""
        ):
            digest.update(chunk)

    return digest.hexdigest()


def normalize_labels(series):

    return (
        pd.Series(series)
        .astype("string")
        .str.strip()
        .str.lower()
    )


def get_algorithm(metadata):

    for key in [
        "selected_algorithm",
        "selected_model",
        "best_model",
        "algorithm",
        "model_name"
    ]:

        value = metadata.get(key)

        if isinstance(value, str) and value:
            return value

    return "unknown"


# =====================================================
# 3. MASTER USER SPLIT VERIFICATION
# =====================================================

master_path = SPLIT_DIR / "master_user_split.csv"

master = pd.read_csv(
    master_path,
    dtype={"user_id": "string"}
)

required = {"user_id", "split"}

if not required.issubset(master.columns):

    raise ValueError(
        "Master split requires user_id and split"
    )

if master["user_id"].isna().any():
    raise ValueError("Missing master user IDs")

if master["user_id"].duplicated().any():
    raise ValueError("Duplicate master user IDs")

master["split"] = normalize_labels(
    master["split"]
)

expected_splits = {
    "train",
    "validation",
    "test"
}

if set(master["split"]) != expected_splits:
    raise ValueError("Unexpected master split labels")

master_users = {
    split: set(
        master.loc[
            master["split"] == split,
            "user_id"
        ]
    )
    for split in expected_splits
}

print("\nMASTER USER SPLIT")

for split in ["train", "validation", "test"]:

    print(
        split,
        ":",
        len(master_users[split])
    )

if (
    master_users["train"] & master_users["test"]
    or master_users["validation"] & master_users["test"]
    or master_users["train"] & master_users["validation"]
):

    raise ValueError("Master user leakage detected")

print("Master split verification: SUCCESS")

# =====================================================
# 4. DATASET LOADING AND VERIFICATION
# =====================================================

def load_datasets(config):

    folder = SPLIT_DIR / config["id"]

    target = config["target"]

    train = pd.read_csv(
        folder / "train.csv",
        usecols=["user_id", target],
        dtype={"user_id": "string"}
    )

    validation = pd.read_csv(
        folder / "validation.csv",
        usecols=["user_id"],
        dtype={"user_id": "string"}
    )

    test = pd.read_csv(
        folder / "test.csv",
        dtype={"user_id": "string"},
        low_memory=False
    )

    frames = {
        "train": train,
        "validation": validation,
        "test": test
    }

    user_sets = {}

    for split, frame in frames.items():

        if frame.empty:
            raise ValueError(
                f"{split}: Empty dataset"
            )

        if frame["user_id"].isna().any():
            raise ValueError(
                f"{split}: Missing user IDs"
            )

        users = set(frame["user_id"])

        unexpected = users - master_users[split]

        if unexpected:
            raise ValueError(
                f"{split}: Users outside master split"
            )

        user_sets[split] = users

    if (
        user_sets["train"] & user_sets["test"]
        or user_sets["validation"] & user_sets["test"]
        or user_sets["train"] & user_sets["validation"]
    ):

        raise ValueError("User leakage detected")

    if target not in test.columns:

        raise ValueError(
            f"Missing target: {target}"
        )

    if train[target].isna().any():
        raise ValueError("Missing training targets")

    if test[target].isna().any():
        raise ValueError("Missing test targets")

    print("Training users:", len(user_sets["train"]))
    print("Validation users:", len(user_sets["validation"]))
    print("Test users:", len(user_sets["test"]))
    print("Test rows:", len(test))
    print("User overlap: 0")

    return train, test


# =====================================================
# 5. MODEL LOADING
# =====================================================

def load_model(folder, filename):

    model_path = folder / filename

    metadata_path = folder / "model_metadata.json"

    if not model_path.exists():
        raise FileNotFoundError(model_path)

    if not metadata_path.exists():
        raise FileNotFoundError(metadata_path)

    metadata = read_json(metadata_path)

    # Load trusted local trained models only.

    model = joblib.load(model_path)

    if not callable(getattr(model, "predict", None)):
        raise ValueError("Invalid model object")

    return model, metadata, model_path


# =====================================================
# 6. FEATURE PREPARATION - FIXED VERSION
# =====================================================

def prepare_features(frame, model, metadata, target):

    columns = metadata.get("feature_columns")

    if not isinstance(columns, list) or not columns:
        raise ValueError("Missing feature_columns")

    if len(columns) != len(set(columns)):
        raise ValueError("Duplicate feature columns")

    # Prevent obvious target leakage.

    blocked = {
        "user_id",
        target,
        "is_synthetic",
        "data_source"
    }

    invalid = [
        col for col in columns
        if col in blocked
        or col.lower().startswith(
            ("next_", "future_", "target_")
        )
    ]

    if invalid:
        raise ValueError(
            f"Potential leakage features: {invalid}"
        )

    # Check required columns.

    missing = [
        col for col in columns
        if col not in frame.columns
    ]

    if missing:
        raise ValueError(
            f"Missing model features: {missing}"
        )

    # Verify trained model feature order.

    if hasattr(model, "feature_names_in_"):

        trained_columns = list(
            model.feature_names_in_
        )

        if trained_columns != columns:
            raise ValueError(
                "Model feature order mismatch"
            )

    X = frame[columns].copy()

    # Read feature metadata.

    numeric = set(
        metadata.get("numeric_features") or []
    )

    categorical = set(
        metadata.get("categorical_features") or []
    )

    # Support alternative metadata key names.

    numeric.update(
        metadata.get("numeric_columns") or []
    )

    categorical.update(
        metadata.get("categorical_columns") or []
    )

    # Recover fitted preprocessing feature groups.

    if hasattr(model, "named_steps"):

        for step in model.named_steps.values():

            if hasattr(step, "transformers_"):

                for name, transformer, selected in (
                    step.transformers_
                ):

                    if not isinstance(
                        selected,
                        (
                            list,
                            tuple,
                            np.ndarray,
                            pd.Index
                        )
                    ):
                        continue

                    selected = list(selected)

                    if not all(
                        isinstance(col, str)
                        for col in selected
                    ):
                        continue

                    name = name.lower()

                    if name in ["num", "numeric"]:
                        numeric.update(selected)

                    elif name in ["cat", "categorical"]:
                        categorical.update(selected)

    numeric.intersection_update(columns)

    categorical.intersection_update(columns)

    # =================================================
    # MODEL 2 ERROR FIX
    # ALL EIGHT COMPLIANCE FEATURES ARE NUMERIC
    # =================================================

    if target == "next_week_compliance":

        if set(columns) != COMPLIANCE_FEATURES:

            raise ValueError(
                "Unexpected compliance feature schema. "
                f"Actual features: {columns}"
            )

        if categorical:

            raise ValueError(
                "Unexpected categorical metadata: "
                f"{categorical}"
            )

        numeric.update(COMPLIANCE_FEATURES)

        print(
            "Compliance feature fallback: APPLIED"
        )

        print(
            "All 8 compliance features: NUMERIC"
        )

    # Final feature type verification.

    if numeric & categorical:

        raise ValueError(
            "Overlapping feature types: "
            f"{sorted(numeric & categorical)}"
        )

    unresolved = (
        set(columns)
        - numeric
        - categorical
    )

    if unresolved:

        raise ValueError(
            "Unresolved feature types: "
            f"{sorted(unresolved)}"
        )

    numeric = [
        col for col in columns
        if col in numeric
    ]

    categorical = [
        col for col in columns
        if col in categorical
    ]

    # Numeric preprocessing.

    for col in numeric:

        X[col] = pd.to_numeric(
            X[col],
            errors="raise"
        )

        X[col] = X[col].replace(
            [np.inf, -np.inf],
            np.nan
        )

    # Categorical preprocessing.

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

    if list(X.columns) != columns:

        raise ValueError(
            "Final feature order mismatch"
        )

    print("Total input features:", len(columns))
    print("Numeric features:", len(numeric))
    print("Categorical features:", len(categorical))
    print("Feature metadata verification: SUCCESS")

    return X


# =====================================================
# 7. FOOD RECOMMENDATION MODEL
# =====================================================

def binary_targets(series):

    values = pd.to_numeric(
        series,
        errors="raise"
    )

    if not values.isin([0, 1]).all():
        raise ValueError("Invalid binary target")

    return values.astype(int)


def positive_probability(model, X):

    if not hasattr(model, "predict_proba"):

        raise ValueError(
            "Food model has no predict_proba"
        )

    classes = list(model.classes_)

    positive_indices = [
        index
        for index, label in enumerate(classes)
        if str(label).strip().lower()
        in ["1", "1.0", "true"]
    ]

    if len(positive_indices) != 1:

        raise ValueError(
            f"Unknown positive class: {classes}"
        )

    probabilities = model.predict_proba(X)[
        :, positive_indices[0]
    ]

    if not np.isfinite(probabilities).all():
        raise ValueError("Invalid probabilities")

    if not (
        (probabilities >= 0)
        & (probabilities <= 1)
    ).all():

        raise ValueError("Probability outside 0-1")

    return probabilities


def food_metrics(y, probabilities):

    predictions = (
        probabilities >= 0.5
    ).astype(int)

    return {
        "average_precision": float(
            average_precision_score(
                y, probabilities
            )
        ),
        "roc_auc": float(
            roc_auc_score(y, probabilities)
        ),
        "accuracy": float(
            accuracy_score(y, predictions)
        ),
        "precision_at_0_5": float(
            precision_score(
                y,
                predictions,
                zero_division=0
            )
        ),
        "recall_at_0_5": float(
            recall_score(
                y,
                predictions,
                zero_division=0
            )
        ),
        "f1_at_0_5": float(
            f1_score(
                y,
                predictions,
                zero_division=0
            )
        )
    }


def evaluate_food(
    train,
    test,
    original,
    optimized,
    X_original,
    X_optimized,
    folder
):

    y_train = binary_targets(train["ordered"])

    y = binary_targets(test["ordered"])

    if y.nunique() != 2:

        raise ValueError(
            "Food test set requires both classes"
        )

    original_prob = positive_probability(
        original, X_original
    )

    optimized_prob = positive_probability(
        optimized, X_optimized
    )

    baseline_prob = np.full(
        len(y),
        y_train.mean()
    )

    original_metrics = food_metrics(
        y, original_prob
    )

    optimized_metrics = food_metrics(
        y, optimized_prob
    )

    baseline_metrics = food_metrics(
        y, baseline_prob
    )

    # Precision-recall chart.

    fig, ax = plt.subplots(figsize=(8, 6))

    PrecisionRecallDisplay.from_predictions(
        y,
        original_prob,
        name="Original model",
        ax=ax
    )

    PrecisionRecallDisplay.from_predictions(
        y,
        optimized_prob,
        name="Optimized model",
        ax=ax
    )

    ax.axhline(
        y.mean(),
        linestyle="--",
        label="Constant baseline"
    )

    ax.set_title(
        "Food Recommendation - Precision Recall"
    )

    ax.legend()

    fig.tight_layout()

    fig.savefig(
        folder / "precision_recall_curve.png",
        dpi=180
    )

    plt.close(fig)

    predictions = pd.DataFrame({
        "user_id": test["user_id"],
        "actual_ordered": y,
        "original_probability": original_prob,
        "optimized_probability": optimized_prob
    })

    return (
        original_metrics,
        optimized_metrics,
        {"constant": baseline_metrics},
        predictions
    )


# =====================================================
# 8. DIETARY COMPLIANCE MODEL
# =====================================================

def compliance_target(series):

    values = pd.to_numeric(
        series,
        errors="raise"
    )

    if not values.between(0, 1).all():

        raise ValueError(
            "Compliance target outside 0-1"
        )

    return values


def regression_predictions(model, X):

    predictions = np.asarray(
        model.predict(X),
        dtype=float
    )

    if predictions.shape != (len(X),):

        raise ValueError(
            "Unexpected regression prediction shape"
        )

    if not np.isfinite(predictions).all():

        raise ValueError(
            "Invalid regression predictions"
        )

    # Preserve previous evaluation policy:
    # restrict predicted compliance to 0-1.

    return np.clip(predictions, 0, 1)


def compliance_metrics(y, predictions):

    mae = mean_absolute_error(
        y, predictions
    )

    return {
        "mae": float(mae),
        "rmse": float(
            np.sqrt(
                mean_squared_error(
                    y, predictions
                )
            )
        ),
        "r2": float(
            r2_score(y, predictions)
        ),
        "error_percentage_points": float(
            mae * 100
        )
    }


def evaluate_compliance(
    train,
    test,
    original,
    optimized,
    X_original,
    X_optimized,
    folder
):

    target = "next_week_compliance"

    y_train = compliance_target(train[target])

    y = compliance_target(test[target])

    original_pred = regression_predictions(
        original, X_original
    )

    optimized_pred = regression_predictions(
        optimized, X_optimized
    )

    # Dummy baseline.

    dummy_pred = np.full(
        len(y),
        y_train.median()
    )

    # Persistence baseline.

    persistence_pred = compliance_target(
        test["health_compliance_rate"]
    )

    original_metrics = compliance_metrics(
        y, original_pred
    )

    optimized_metrics = compliance_metrics(
        y, optimized_pred
    )

    baselines = {
        "dummy": compliance_metrics(
            y, dummy_pred
        ),
        "persistence": compliance_metrics(
            y, persistence_pred
        )
    }

    # Actual versus predicted chart.

    fig, ax = plt.subplots(figsize=(7, 6))

    ax.scatter(
        y,
        optimized_pred,
        alpha=0.15,
        s=8
    )

    ax.plot(
        [0, 1],
        [0, 1],
        linestyle="--"
    )

    ax.set_xlabel("Actual compliance")
    ax.set_ylabel("Predicted compliance")

    ax.set_title(
        "Optimized Dietary Compliance Model"
    )

    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)

    fig.tight_layout()

    fig.savefig(
        folder / "actual_vs_predicted.png",
        dpi=180
    )

    plt.close(fig)

    predictions = pd.DataFrame({
        "user_id": test["user_id"],
        "actual_compliance": y,
        "original_prediction": original_pred,
        "optimized_prediction": optimized_pred,
        "optimized_absolute_error": np.abs(
            y - optimized_pred
        )
    })

    return (
        original_metrics,
        optimized_metrics,
        baselines,
        predictions
    )


# =====================================================
# 9. HEALTH TREND LABEL DECODING
# =====================================================

def decode_health_predictions(
    predictions,
    metadata
):

    predictions = np.asarray(predictions)

    normalized = normalize_labels(predictions)

    if set(normalized).issubset(
        set(HEALTH_CLASSES)
    ):

        return normalized.to_numpy(dtype=str)

    mapping = metadata.get("label_mapping")

    reverse = {}

    if isinstance(mapping, dict):

        if set(mapping.keys()) == set(HEALTH_CLASSES):

            reverse = {
                int(value): label
                for label, value in mapping.items()
            }

        elif set(mapping.values()) == set(HEALTH_CLASSES):

            reverse = {
                int(key): value
                for key, value in mapping.items()
            }

    if not reverse:

        mapping = metadata.get(
            "reverse_label_mapping"
        )

        if isinstance(mapping, dict):

            reverse = {
                int(key): value
                for key, value in mapping.items()
            }

    if not reverse:

        labels = metadata.get("label_classes")

        if labels is None:

            labels = metadata.get("class_names")

        if (
            isinstance(labels, list)
            and len(labels) == len(HEALTH_CLASSES)
            and set(labels) == set(HEALTH_CLASSES)
        ):

            reverse = dict(enumerate(labels))

    if (
        len(reverse) != len(HEALTH_CLASSES)
        or set(reverse.values()) != set(HEALTH_CLASSES)
    ):

        raise ValueError(
            "Cannot safely decode health labels"
        )

    decoded = []

    for value in predictions:

        number = float(value)

        if not number.is_integer():

            raise ValueError(
                "Invalid encoded health label"
            )

        index = int(number)

        if index not in reverse:

            raise ValueError(
                f"Unknown health class: {index}"
            )

        decoded.append(reverse[index])

    return np.asarray(decoded)


# =====================================================
# 10. HEALTH TREND MODEL EVALUATION
# =====================================================

def health_targets(series):

    labels = normalize_labels(series)

    if labels.isna().any():
        raise ValueError("Missing health labels")

    if not set(labels).issubset(
        set(HEALTH_CLASSES)
    ):

        raise ValueError("Unknown health labels")

    return labels.to_numpy(dtype=str)


def health_metrics(y, predictions):

    return {
        "accuracy": float(
            accuracy_score(y, predictions)
        ),
        "balanced_accuracy": float(
            balanced_accuracy_score(
                y, predictions
            )
        ),
        "macro_f1": float(
            f1_score(
                y,
                predictions,
                labels=HEALTH_CLASSES,
                average="macro",
                zero_division=0
            )
        ),
        "weighted_f1": float(
            f1_score(
                y,
                predictions,
                average="weighted",
                zero_division=0
            )
        )
    }


def evaluate_health(
    train,
    test,
    original,
    optimized,
    X_original,
    X_optimized,
    original_metadata,
    optimized_metadata,
    folder
):

    target = "next_quarter_health_trend"

    y_train = health_targets(train[target])

    y = health_targets(test[target])

    if set(y) != set(HEALTH_CLASSES):

        raise ValueError(
            "Health test set missing target classes"
        )

    original_pred = decode_health_predictions(
        original.predict(X_original),
        original_metadata
    )

    optimized_pred = decode_health_predictions(
        optimized.predict(X_optimized),
        optimized_metadata
    )

    majority = pd.Series(
        y_train
    ).mode().iloc[0]

    dummy_pred = np.full(
        len(y),
        majority
    )

    persistence_pred = health_targets(
        test["health_trend"]
    )

    original_metrics = health_metrics(
        y, original_pred
    )

    optimized_metrics = health_metrics(
        y, optimized_pred
    )

    baselines = {
        "dummy": health_metrics(
            y, dummy_pred
        ),
        "persistence": health_metrics(
            y, persistence_pred
        )
    }

    # Classification reports and confusion matrices.

    for name, prediction in [
        ("original", original_pred),
        ("optimized", optimized_pred)
    ]:

        report = classification_report(
            y,
            prediction,
            labels=HEALTH_CLASSES,
            output_dict=True,
            zero_division=0
        )

        pd.DataFrame(report).T.to_csv(
            folder /
            f"{name}_classification_report.csv"
        )

        matrix = confusion_matrix(
            y,
            prediction,
            labels=HEALTH_CLASSES
        )

        pd.DataFrame(
            matrix,
            index=HEALTH_CLASSES,
            columns=HEALTH_CLASSES
        ).to_csv(
            folder /
            f"{name}_confusion_matrix.csv"
        )

        fig, ax = plt.subplots(figsize=(7, 6))

        image = ax.imshow(
            matrix,
            cmap="Blues"
        )

        fig.colorbar(image, ax=ax)

        ax.set_xticks(
            range(len(HEALTH_CLASSES)),
            HEALTH_CLASSES
        )

        ax.set_yticks(
            range(len(HEALTH_CLASSES)),
            HEALTH_CLASSES
        )

        ax.set_xlabel("Predicted")
        ax.set_ylabel("Actual")

        ax.set_title(
            f"{name.title()} Health Trend Model"
        )

        for i in range(len(HEALTH_CLASSES)):

            for j in range(len(HEALTH_CLASSES)):

                ax.text(
                    j,
                    i,
                    str(matrix[i, j]),
                    ha="center",
                    va="center",
                    color=(
                        "white"
                        if matrix[i, j] > matrix.max() / 2
                        else "black"
                    )
                )

        fig.tight_layout()

        fig.savefig(
            folder /
            f"{name}_confusion_matrix.png",
            dpi=180
        )

        plt.close(fig)

    predictions = pd.DataFrame({
        "user_id": test["user_id"],
        "actual_health_trend": y,
        "original_prediction": original_pred,
        "optimized_prediction": optimized_pred
    })

    return (
        original_metrics,
        optimized_metrics,
        baselines,
        predictions
    )


# =====================================================
# 11. PERFORMANCE COMPARISON CHART
# =====================================================

def create_comparison_chart(
    config,
    original_score,
    optimized_score,
    baseline_score,
    folder
):

    fig, ax = plt.subplots(figsize=(8, 5))

    names = [
        "Original",
        "Optimized",
        "Best baseline"
    ]

    values = [
        original_score,
        optimized_score,
        baseline_score
    ]

    bars = ax.bar(names, values)

    ax.bar_label(
        bars,
        fmt="%.6f",
        padding=4
    )

    ax.set_ylim(
        0,
        max(values) * 1.25 + 0.000001
    )

    ax.set_title(config["name"])

    ax.set_ylabel(config["metric"])

    ax.set_xlabel(
        "Higher is better"
        if config["direction"] == "maximize"
        else "Lower is better"
    )

    fig.tight_layout()

    fig.savefig(
        folder / "test_performance_comparison.png",
        dpi=180
    )

    plt.close(fig)


# =====================================================
# 12. EVALUATE INDIVIDUAL MODEL
# =====================================================

def evaluate_model(config):

    model_id = config["id"]

    folder = REPORT_DIR / model_id

    folder.mkdir(parents=True, exist_ok=True)

    print("\n" + "=" * 70)
    print("EVALUATING:", config["name"])
    print("=" * 70)

    train, test = load_datasets(config)

    original, original_meta, original_path = load_model(
        ORIGINAL_DIR / model_id,
        config["filename"]
    )

    optimized, optimized_meta, optimized_path = load_model(
        OPTIMIZED_DIR / model_id,
        config["filename"]
    )

    original_hash = file_hash(original_path)

    optimized_hash = file_hash(optimized_path)

    print("\nORIGINAL MODEL FEATURES")

    X_original = prepare_features(
        test,
        original,
        original_meta,
        config["target"]
    )

    print("\nOPTIMIZED MODEL FEATURES")

    X_optimized = prepare_features(
        test,
        optimized,
        optimized_meta,
        config["target"]
    )

    print(
        "Original algorithm:",
        get_algorithm(original_meta)
    )

    print(
        "Optimized algorithm:",
        get_algorithm(optimized_meta)
    )

    if model_id == "model1_food":

        evaluation = evaluate_food(
            train,
            test,
            original,
            optimized,
            X_original,
            X_optimized,
            folder
        )

    elif model_id == "model2_compliance":

        evaluation = evaluate_compliance(
            train,
            test,
            original,
            optimized,
            X_original,
            X_optimized,
            folder
        )

    else:

        evaluation = evaluate_health(
            train,
            test,
            original,
            optimized,
            X_original,
            X_optimized,
            original_meta,
            optimized_meta,
            folder
        )

    (
        original_metrics,
        optimized_metrics,
        baselines,
        predictions
    ) = evaluation

    metric = config["metric"]

    original_score = original_metrics[metric]

    optimized_score = optimized_metrics[metric]

    baseline_scores = [
        values[metric]
        for values in baselines.values()
    ]

    if config["direction"] == "maximize":

        strongest_baseline = max(
            baseline_scores
        )

        difference = (
            optimized_score - original_score
        )

        baseline_passed = (
            optimized_score > strongest_baseline
        )

    else:

        strongest_baseline = min(
            baseline_scores
        )

        difference = (
            original_score - optimized_score
        )

        baseline_passed = (
            optimized_score < strongest_baseline
        )

    improvement = (
        difference / original_score * 100
        if original_score > 0
        else None
    )

    # Verify model files remain unchanged.

    if file_hash(original_path) != original_hash:

        raise ValueError(
            "Original model file changed"
        )

    if file_hash(optimized_path) != optimized_hash:

        raise ValueError(
            "Optimized model file changed"
        )

    result = {
        "model_id": model_id,
        "model_name": config["name"],
        "original_algorithm": get_algorithm(
            original_meta
        ),
        "optimized_algorithm": get_algorithm(
            optimized_meta
        ),
        "test_rows": len(test),
        "test_users": int(
            test["user_id"].nunique()
        ),
        "metric": metric,
        "original_score": float(original_score),
        "optimized_score": float(optimized_score),
        "strongest_baseline": float(
            strongest_baseline
        ),
        "relative_improvement_percent": improvement,
        "optimization_improved": bool(
            difference > 0
        ),
        "baseline_passed": bool(
            baseline_passed
        ),
        "model_files_unchanged": True,
        "evaluation_type": "reused_test_set",
        "fresh_holdout_evaluated": False,
        "clinical_validation": False,
        "deployment_ready": False
    }

    # Save prediction results.

    predictions["is_synthetic"] = True

    predictions.to_csv(
        folder / "test_predictions.csv",
        index=False
    )

    # Save evaluation metrics.

    save_json(
        {
            "summary": result,
            "original_metrics": original_metrics,
            "optimized_metrics": optimized_metrics,
            "baseline_metrics": baselines,
            "original_model_sha256": original_hash,
            "optimized_model_sha256": optimized_hash
        },
        folder / "evaluation_metrics.json"
    )

    comparison = pd.DataFrame([
        {
            "model": "original",
            **original_metrics
        },
        {
            "model": "optimized",
            **optimized_metrics
        },
        *[
            {
                "model": name,
                **values
            }
            for name, values in baselines.items()
        ]
    ])

    comparison.to_csv(
        folder / "metrics_comparison.csv",
        index=False
    )

    create_comparison_chart(
        config,
        original_score,
        optimized_score,
        strongest_baseline,
        folder
    )

    print("\nTEST EVALUATION RESULTS")

    print("Metric:", metric)

    print(
        "Original score:",
        round(original_score, 6)
    )

    print(
        "Optimized score:",
        round(optimized_score, 6)
    )

    print(
        "Strongest baseline:",
        round(strongest_baseline, 6)
    )

    if improvement is not None:

        print(
            "Relative improvement:",
            round(improvement, 2),
            "%"
        )

    print(
        "Optimization improved:",
        difference > 0
    )

    print(
        "Baseline passed:",
        baseline_passed
    )

    print("Model files unchanged: YES")
    print("Evaluation status: SUCCESS")

    return result


# =====================================================
# 13. RUN ALL THREE MODEL EVALUATIONS
# =====================================================

results = []

errors = []

for config in CONFIGS:

    try:

        result = evaluate_model(config)

        # Count success only after all reports
        # have been generated successfully.

        results.append(result)

    except Exception as error:

        errors.append({
            "model_id": config["id"],
            "error": str(error)
        })

        print("EVALUATION FAILED:", error)

    finally:

        plt.close("all")
        gc.collect()


# =====================================================
# 14. SAVE FINAL EVALUATION REPORT
# =====================================================

save_json(
    errors,
    REPORT_DIR / "evaluation_errors.json"
)

results_df = pd.DataFrame(results)

results_df.to_csv(
    REPORT_DIR /
    "final_optimized_test_evaluation.csv",
    index=False
)

if results:

    display_columns = [
        "model_id",
        "metric",
        "original_score",
        "optimized_score",
        "strongest_baseline",
        "relative_improvement_percent",
        "baseline_passed"
    ]

    print("\n" + "=" * 70)

    print("FINAL MODEL EVALUATION COMPARISON")

    print("=" * 70)

    print(
        results_df[display_columns]
        .round(6)
        .to_string(index=False)
    )

improved_count = sum(
    row["optimization_improved"]
    for row in results
)

baseline_count = sum(
    row["baseline_passed"]
    for row in results
)

summary = {
    "project": "NutriCare AI",
    "dataset_source": "NutriRecIndia19M",
    "dataset_type": "synthetic",
    "total_models": len(CONFIGS),
    "models_evaluated": len(results),
    "models_improved": improved_count,
    "models_passing_baselines": baseline_count,
    "evaluation_errors": len(errors),
    "evaluation_type": "reused_test_set",
    "retraining_performed": False,
    "tuning_performed": False,
    "fresh_holdout_required": True,
    "clinical_validation": False,
    "deployment_ready": False,
    "results": results
}

save_json(
    summary,
    REPORT_DIR / "evaluation_summary.json"
)

# =====================================================
# 15. OVERALL IMPROVEMENT CHART
# =====================================================

if results:

    chart_df = results_df.dropna(
        subset=["relative_improvement_percent"]
    )

    if not chart_df.empty:

        fig, ax = plt.subplots(
            figsize=(10, 5)
        )

        bars = ax.barh(
            chart_df["model_name"],
            chart_df[
                "relative_improvement_percent"
            ]
        )

        ax.bar_label(
            bars,
            fmt="%.2f%%",
            padding=4
        )

        ax.axvline(
            0,
            linestyle="--"
        )

        ax.set_title(
            "NutriCare AI - Test Set Model Improvement"
        )

        ax.set_xlabel(
            "Relative improvement (%)"
        )

        ax.margins(x=0.25)

        fig.tight_layout()

        fig.savefig(
            REPORT_DIR /
            "overall_test_improvement.png",
            dpi=180
        )

        plt.close(fig)


# =====================================================
# 16. FINAL TERMINAL SUMMARY
# =====================================================

print("\n" + "=" * 70)

print("FINAL OPTIMIZED TEST EVALUATION SUMMARY")

print("=" * 70)

print("Total models:", len(CONFIGS))

print("Models evaluated:", len(results))

print("Models improved:", improved_count)

print(
    "Models passing baselines:",
    baseline_count
)

print("Evaluation errors:", len(errors))

print("Model retraining: NO")

print("Hyperparameter tuning: NO")

print("Evaluation dataset: EXISTING TEST SET")

print("Fresh independent holdout: PENDING")

print("Clinical validation: PENDING")

print("Clinical deployment: NOT APPROVED")

print("Reports saved:", REPORT_DIR)

if errors:

    print("\nERROR DETAILS")

    for error in errors:
        print(error)

    raise SystemExit(
        "Evaluation incomplete. Review errors."
    )

if len(results) != len(CONFIGS):

    raise SystemExit(
        "Not all models were evaluated."
    )

print("\n" + "=" * 70)

print(
    "ALL THREE OPTIMIZED MODEL EVALUATIONS COMPLETED"
)

print("=" * 70)
