
from pathlib import Path
import json
import time
import joblib
import numpy as np
import pandas as pd
import sklearn

from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import (
    OneHotEncoder,
    StandardScaler
)

from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier

from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    classification_report,
    confusion_matrix
)

# =====================================================
# NUTRICARE AI
# STEP 9.3 - HEALTH TREND MODEL TRAINING
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

SPLIT_DIR = (
    BASE_DIR / "data" / "splits" / "model3_health"
)

MODEL_DIR = (
    BASE_DIR / "models" / "model3_health"
)

REPORT_DIR = (
    BASE_DIR / "reports" / "training" / "model3_health"
)

MODEL_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

RANDOM_STATE = 42

TARGET = "next_quarter_health_trend"

CLASSES = [
    "improving",
    "stable",
    "declining"
]

print("=" * 65)
print("NUTRICARE AI - HEALTH TREND MODEL TRAINING")
print("=" * 65)

# =====================================================
# 1. LOAD TRAINING AND VALIDATION DATA
# =====================================================

train_df = pd.read_csv(
    SPLIT_DIR / "train.csv",
    dtype={"user_id": "string"},
    low_memory=False
)

validation_df = pd.read_csv(
    SPLIT_DIR / "validation.csv",
    dtype={"user_id": "string"},
    low_memory=False
)

print("\nDATASET INFORMATION")
print("Training shape:", train_df.shape)
print("Validation shape:", validation_df.shape)
print("Test dataset: Reserved for final evaluation")

# =====================================================
# 2. VERIFY USER LEAKAGE
# =====================================================

if train_df["user_id"].isna().any():
    raise ValueError("Missing training user IDs")

if validation_df["user_id"].isna().any():
    raise ValueError("Missing validation user IDs")

train_users = set(train_df["user_id"])

validation_users = set(
    validation_df["user_id"]
)

overlap = train_users.intersection(
    validation_users
)

if overlap:
    raise ValueError("User leakage detected")

print("\nUser overlap:", len(overlap))
print("User leakage validation: SUCCESS")

# =====================================================
# 3. SELECT NUMERIC FEATURES
# =====================================================

numeric_features = [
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
    "quarter"
]

categorical_features = [
    "health_trend"
]

feature_columns = (
    numeric_features + categorical_features
)

required_columns = (
    feature_columns + [TARGET]
)

# =====================================================
# 4. VERIFY REQUIRED COLUMNS
# =====================================================

for name, frame in [
    ("Training", train_df),
    ("Validation", validation_df)
]:

    missing_columns = [
        col for col in required_columns
        if col not in frame.columns
    ]

    if missing_columns:
        raise ValueError(
            f"{name}: Missing columns "
            f"{missing_columns}"
        )

    # Verify next-quarter target alignment
    if {
        "quarter_index",
        "target_quarter_index"
    }.issubset(frame.columns):

        gap = (
            pd.to_numeric(
                frame["target_quarter_index"],
                errors="raise"
            )
            - pd.to_numeric(
                frame["quarter_index"],
                errors="raise"
            )
        )

        if not gap.eq(1).all():
            raise ValueError(
                f"{name}: Invalid target alignment"
            )

print("Column verification: SUCCESS")

# =====================================================
# 5. CREATE MODEL INPUTS AND TARGETS
# =====================================================

X_train = train_df[
    feature_columns
].copy()

X_validation = validation_df[
    feature_columns
].copy()

y_train = (
    train_df[TARGET]
    .astype("string")
    .str.strip()
    .str.lower()
)

y_validation = (
    validation_df[TARGET]
    .astype("string")
    .str.strip()
    .str.lower()
)

# =====================================================
# 6. VALIDATE TARGET CLASSES
# =====================================================

for name, target_values in [
    ("Training", y_train),
    ("Validation", y_validation)
]:

    if target_values.isna().any():
        raise ValueError(
            f"{name}: Missing target values"
        )

    if set(target_values.unique()) != set(CLASSES):
        raise ValueError(
            f"{name}: Invalid or missing classes. "
            f"Found: {target_values.unique()}"
        )

y_train = y_train.astype(str)
y_validation = y_validation.astype(str)

# =====================================================
# 7. STANDARDIZE FEATURE DATA TYPES
# =====================================================

for frame in [X_train, X_validation]:

    for col in numeric_features:

        frame[col] = pd.to_numeric(
            frame[col],
            errors="coerce"
        ).replace(
            [np.inf, -np.inf],
            np.nan
        )

    for col in categorical_features:

        frame[col] = (
            frame[col]
            .astype("string")
            .str.strip()
            .str.lower()
            .replace("", pd.NA)
            .fillna("unknown")
            .astype(str)
        )

# Current health trend must be valid for
# persistence baseline comparison.

for name, frame in [
    ("Training", X_train),
    ("Validation", X_validation)
]:

    if not frame["health_trend"].isin(CLASSES).all():
        raise ValueError(
            f"{name}: Invalid current health trend"
        )

# Remove completely missing numeric features

empty_numeric = [
    col for col in numeric_features
    if X_train[col].isna().all()
]

numeric_features = [
    col for col in numeric_features
    if col not in empty_numeric
]

feature_columns = (
    numeric_features + categorical_features
)

X_train = X_train[feature_columns]
X_validation = X_validation[feature_columns]

print("\nExcluded empty features:", empty_numeric)

print("\nMODEL INPUT FEATURES")

for index, col in enumerate(
    feature_columns,
    start=1
):
    print(f"{index}. {col}")

# =====================================================
# 8. DISPLAY TARGET DISTRIBUTION
# =====================================================

print("\nTRAINING TARGET DISTRIBUTION")

print(
    y_train.value_counts().to_string()
)

print("\nTRAINING TARGET PERCENTAGE")

print(
    (y_train.value_counts(normalize=True) * 100)
    .round(2)
    .to_string()
)

print("\nVALIDATION TARGET DISTRIBUTION")

print(
    y_validation.value_counts().to_string()
)

# =====================================================
# 9. CREATE PREPROCESSING PIPELINE
# =====================================================

def create_preprocessor():

    numeric_pipeline = Pipeline([

        (
            "imputer",
            SimpleImputer(
                strategy="median",
                add_indicator=True
            )
        ),

        (
            "scaler",
            StandardScaler()
        )
    ])

    categorical_pipeline = Pipeline([

        (
            "encoder",
            OneHotEncoder(
                handle_unknown="ignore"
            )
        )
    ])

    return ColumnTransformer(

        transformers=[

            (
                "numeric",
                numeric_pipeline,
                numeric_features
            ),

            (
                "categorical",
                categorical_pipeline,
                categorical_features
            )
        ],

        remainder="drop"
    )

# =====================================================
# 10. MODEL EVALUATION FUNCTION
# =====================================================

def evaluate_model(
    model_name,
    actual,
    predicted,
    training_seconds=0
):

    return {

        "model": model_name,

        "accuracy": float(
            accuracy_score(actual, predicted)
        ),

        "balanced_accuracy": float(
            balanced_accuracy_score(
                actual,
                predicted
            )
        ),

        "macro_precision": float(
            precision_score(
                actual,
                predicted,
                labels=CLASSES,
                average="macro",
                zero_division=0
            )
        ),

        "macro_recall": float(
            recall_score(
                actual,
                predicted,
                labels=CLASSES,
                average="macro",
                zero_division=0
            )
        ),

        "macro_f1": float(
            f1_score(
                actual,
                predicted,
                labels=CLASSES,
                average="macro",
                zero_division=0
            )
        ),

        "weighted_f1": float(
            f1_score(
                actual,
                predicted,
                labels=CLASSES,
                average="weighted",
                zero_division=0
            )
        ),

        "training_seconds": float(
            training_seconds
        )
    }

# =====================================================
# 11. SAVE EVALUATION REPORTS
# =====================================================

def save_reports(model_name, actual, predicted):

    report = classification_report(
        actual,
        predicted,
        labels=CLASSES,
        output_dict=True,
        zero_division=0
    )

    pd.DataFrame(
        report
    ).transpose().to_csv(

        REPORT_DIR /
        f"{model_name}_classification_report.csv"
    )

    matrix = confusion_matrix(
        actual,
        predicted,
        labels=CLASSES
    )

    pd.DataFrame(

        matrix,

        index=[
            f"actual_{label}"
            for label in CLASSES
        ],

        columns=[
            f"predicted_{label}"
            for label in CLASSES
        ]

    ).to_csv(

        REPORT_DIR /
        f"{model_name}_confusion_matrix.csv"
    )

# =====================================================
# 12. PERSISTENCE BASELINE
# =====================================================

results = []

persistence_predictions = (
    X_validation["health_trend"]
    .to_numpy()
)

persistence_metrics = evaluate_model(
    "persistence_baseline",
    y_validation,
    persistence_predictions
)

results.append(persistence_metrics)

save_reports(
    "persistence_baseline",
    y_validation,
    persistence_predictions
)

print("\nPERSISTENCE BASELINE")

for key, value in persistence_metrics.items():

    if key != "model":
        print(f"{key}: {value:.4f}")

# =====================================================
# 13. DEFINE MACHINE LEARNING MODELS
# =====================================================

models = {

    "dummy_baseline": DummyClassifier(
        strategy="most_frequent"
    ),

    "logistic_regression": LogisticRegression(
        max_iter=1000,
        class_weight="balanced",
        solver="lbfgs",
        random_state=RANDOM_STATE
    ),

    "random_forest": RandomForestClassifier(
        n_estimators=200,
        max_depth=12,
        min_samples_leaf=5,
        max_features="sqrt",
        class_weight="balanced_subsample",
        n_jobs=2,
        random_state=RANDOM_STATE
    )
}

best_model_name = None
best_pipeline = None
best_score = -np.inf

# =====================================================
# 14. TRAIN AND VALIDATE MODELS
# =====================================================

for model_name, estimator in models.items():

    print("\n" + "=" * 65)
    print("TRAINING:", model_name.upper())
    print("=" * 65)

    pipeline = Pipeline([

        (
            "preprocessor",
            create_preprocessor()
        ),

        (
            "classifier",
            estimator
        )
    ])

    start_time = time.perf_counter()

    pipeline.fit(
        X_train,
        y_train
    )

    training_seconds = (
        time.perf_counter() - start_time
    )

    print("Training completed")

    predictions = pipeline.predict(
        X_validation
    )

    metrics = evaluate_model(
        model_name,
        y_validation,
        predictions,
        training_seconds
    )

    results.append(metrics)

    print("\nVALIDATION METRICS")

    for key, value in metrics.items():

        if key != "model":
            print(f"{key}: {value:.4f}")

    save_reports(
        model_name,
        y_validation,
        predictions
    )

    # Save validation predictions

    prediction_report = pd.DataFrame({

        "user_id":
            validation_df["user_id"].values,

        "current_health_trend":
            X_validation["health_trend"].values,

        "actual_next_quarter_trend":
            y_validation.values,

        "predicted_next_quarter_trend":
            predictions
    })

    prediction_report.to_csv(

        REPORT_DIR /
        f"{model_name}_validation_predictions.csv",

        index=False
    )

    # Select best learned model using Macro F1

    if model_name != "dummy_baseline":

        score = metrics["macro_f1"]

        if score > best_score:

            best_score = score
            best_model_name = model_name
            best_pipeline = pipeline

# =====================================================
# 15. FINAL MODEL COMPARISON
# =====================================================

results_df = pd.DataFrame(
    results
).sort_values(

    "macro_f1",
    ascending=False
)

results_df.to_csv(
    REPORT_DIR / "model_comparison.csv",
    index=False
)

print("\n" + "=" * 65)
print("FINAL MODEL COMPARISON")
print("=" * 65)

print(
    results_df.round(4).to_string(index=False)
)

# =====================================================
# 16. BASELINE COMPARISON
# =====================================================

if best_pipeline is None:
    raise ValueError("No trained model available")

dummy_score = float(

    results_df.loc[
        results_df["model"].eq("dummy_baseline"),
        "macro_f1"
    ].iloc[0]
)

persistence_score = float(
    persistence_metrics["macro_f1"]
)

strongest_baseline = max(
    dummy_score,
    persistence_score
)

baseline_passed = bool(
    best_score > strongest_baseline
)

print("\nBASELINE COMPARISON")

print(
    "Dummy Macro F1:",
    round(dummy_score, 4)
)

print(
    "Persistence Macro F1:",
    round(persistence_score, 4)
)

print(
    "Best learned Macro F1:",
    round(best_score, 4)
)

print(
    "Outperformed both baselines:",
    baseline_passed
)

# =====================================================
# 17. SAVE BEST MODEL
# =====================================================

model_path = (
    MODEL_DIR / "health_trend_model.joblib"
)

joblib.dump(
    best_pipeline,
    model_path,
    compress=3
)

# =====================================================
# 18. SAVE MODEL METADATA
# =====================================================

metadata = {

    "project": "NutriCare AI",

    "model_name": best_model_name,

    "model_task":
        "Synthetic next-quarter health trend classification",

    "target": TARGET,

    "target_classes": [
        str(label)
        for label in best_pipeline.classes_
    ],

    "numeric_features": numeric_features,

    "categorical_features": categorical_features,

    "feature_columns": feature_columns,

    "excluded_empty_features": empty_numeric,

    "selection_metric": "macro_f1",

    "validation_macro_f1": float(best_score),

    "dummy_baseline_macro_f1": dummy_score,

    "persistence_baseline_macro_f1":
        persistence_score,

    "outperformed_baselines": baseline_passed,

    "training_rows": len(X_train),

    "validation_rows": len(X_validation),

    "random_state": RANDOM_STATE,

    "sklearn_version": sklearn.__version__,

    "data_source": "NutriRecIndia19M",

    "is_synthetic": True,

    "clinical_validation": False,

    "probability_calibrated": False,

    "test_evaluation_completed": False,

    "deployment_ready": False
}

metadata_path = (
    MODEL_DIR / "model_metadata.json"
)

with open(
    metadata_path,
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        metadata,
        file,
        indent=4
    )

# =====================================================
# 19. VERIFY SAVED MODEL
# =====================================================

loaded_model = joblib.load(
    model_path
)

sample = X_validation.head(10)

sample_predictions = (
    loaded_model.predict(sample)
)

original_predictions = (
    best_pipeline.predict(sample)
)

if not np.array_equal(
    sample_predictions,
    original_predictions
):

    raise ValueError(
        "Saved model verification failed"
    )

sample_scores = (
    loaded_model.predict_proba(sample)
)

sample_output = pd.DataFrame({

    "user_id":
        validation_df["user_id"]
        .head(10).values,

    "current_bmi":
        X_validation["current_bmi"]
        .head(10).values,

    "current_health_trend":
        X_validation["health_trend"]
        .head(10).values,

    "actual_next_quarter_trend":
        y_validation.head(10).values,

    "predicted_next_quarter_trend":
        sample_predictions
})

# Use actual model class order

for index, label in enumerate(
    loaded_model.classes_
):

    sample_output[
        f"score_{label}"
    ] = sample_scores[:, index].round(4)

sample_output.to_csv(
    REPORT_DIR / "sample_predictions.csv",
    index=False
)

print("\nSAMPLE VALIDATION PREDICTIONS")

print(
    sample_output.to_string(index=False)
)

# =====================================================
# 20. FINAL TRAINING SUMMARY
# =====================================================

best_metrics = results_df.loc[
    results_df["model"].eq(best_model_name)
].iloc[0]

print("\n" + "=" * 65)
print("FINAL HEALTH MODEL TRAINING SUMMARY")
print("=" * 65)

print("Best model:", best_model_name)

print(
    "Validation accuracy:",
    round(float(best_metrics["accuracy"]), 4)
)

print(
    "Validation balanced accuracy:",
    round(
        float(best_metrics["balanced_accuracy"]),
        4
    )
)

print(
    "Validation Macro F1:",
    round(best_score, 4)
)

print(
    "Dummy baseline Macro F1:",
    round(dummy_score, 4)
)

print(
    "Persistence baseline Macro F1:",
    round(persistence_score, 4)
)

print(
    "Outperformed both baselines:",
    baseline_passed
)

print("Model saved:", model_path)
print("Metadata saved:", metadata_path)
print("Reports saved:", REPORT_DIR)

print("Saved model verification: SUCCESS")
print("Test evaluation: PENDING")

if not baseline_passed:

    print(
        "WARNING: Model did not outperform "
        "both baselines. Do not deploy."
    )

print("\n" + "=" * 65)
print("HEALTH TREND MODEL TRAINING COMPLETED")
print("=" * 65)
