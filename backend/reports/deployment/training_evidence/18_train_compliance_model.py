
from pathlib import Path
import json
import time
import joblib
import numpy as np
import pandas as pd
import sklearn

from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler

from sklearn.dummy import DummyRegressor
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score
)

# =====================================================
# NUTRICARE AI
# STEP 9.2 - DIETARY COMPLIANCE MODEL TRAINING
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

SPLIT_DIR = (
    BASE_DIR / "data" / "splits" / "model2_compliance"
)

MODEL_DIR = (
    BASE_DIR / "models" / "model2_compliance"
)

REPORT_DIR = (
    BASE_DIR / "reports" / "training" / "model2_compliance"
)

MODEL_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

RANDOM_STATE = 42

TARGET = "next_week_compliance"

print("=" * 65)
print("NUTRICARE AI - COMPLIANCE MODEL TRAINING")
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
# 3. SELECT MODEL INPUT FEATURES
# =====================================================

feature_columns = [
    "health_compliance_rate",
    "previous_week_compliance",
    "weekly_compliance_change",
    "compliance_rolling_3weeks",
    "compliance_rolling_4weeks",
    "compliance_std_4weeks",
    "month",
    "week_of_year"
]

required_columns = (
    feature_columns + [TARGET]
)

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

print("\nMODEL INPUT FEATURES")

for index, col in enumerate(
    feature_columns, start=1
):
    print(f"{index}. {col}")

# =====================================================
# 4. CREATE INPUT AND TARGET DATA
# =====================================================

X_train = train_df[
    feature_columns
].copy()

X_validation = validation_df[
    feature_columns
].copy()

y_train = pd.to_numeric(
    train_df[TARGET],
    errors="raise"
)

y_validation = pd.to_numeric(
    validation_df[TARGET],
    errors="raise"
)

# Validate target values

for name, target_values in [
    ("Training", y_train),
    ("Validation", y_validation)
]:

    if target_values.isna().any():
        raise ValueError(
            f"{name}: Missing target values"
        )

    if not target_values.between(0, 1).all():
        raise ValueError(
            f"{name}: Invalid compliance values"
        )

# =====================================================
# 5. STANDARDIZE NUMERIC FEATURES
# =====================================================

for frame in [X_train, X_validation]:

    for col in feature_columns:

        frame[col] = pd.to_numeric(
            frame[col],
            errors="coerce"
        ).replace(
            [np.inf, -np.inf],
            np.nan
        )

# Current compliance is required
# for persistence baseline comparison.

for name, frame in [
    ("Training", X_train),
    ("Validation", X_validation)
]:

    if not frame[
        "health_compliance_rate"
    ].between(0, 1).all():

        raise ValueError(
            f"{name}: Invalid current compliance"
        )

# Remove completely missing training features

empty_features = [
    col for col in feature_columns
    if X_train[col].isna().all()
]

feature_columns = [
    col for col in feature_columns
    if col not in empty_features
]

X_train = X_train[feature_columns]

X_validation = X_validation[
    feature_columns
]

print("\nExcluded empty features:", empty_features)

print("Final input features:", len(feature_columns))

# =====================================================
# 6. DISPLAY TARGET STATISTICS
# =====================================================

print("\nTRAINING TARGET STATISTICS")

print(
    y_train.describe().to_string()
)

print("\nVALIDATION TARGET STATISTICS")

print(
    y_validation.describe().to_string()
)

# =====================================================
# 7. DEFINE MODEL EVALUATION FUNCTION
# =====================================================

def evaluate_model(
    model_name,
    actual,
    predicted,
    training_seconds=0
):

    # Compliance predictions must be
    # within the valid range of 0 to 1.

    predicted = np.clip(
        predicted, 0, 1
    )

    mae = mean_absolute_error(
        actual,
        predicted
    )

    mse = mean_squared_error(
        actual,
        predicted
    )

    rmse = np.sqrt(mse)

    r2 = r2_score(
        actual,
        predicted
    )

    return {
        "model": model_name,
        "mae": float(mae),
        "rmse": float(rmse),
        "r2": float(r2),
        "mae_percentage_points": float(mae * 100),
        "training_seconds": float(training_seconds)
    }

# =====================================================
# 8. PERSISTENCE BASELINE
# =====================================================

results = []

persistence_predictions = (
    X_validation["health_compliance_rate"]
    .to_numpy()
)

persistence_metrics = evaluate_model(
    "persistence_baseline",
    y_validation,
    persistence_predictions
)

results.append(
    persistence_metrics
)

print("\nPERSISTENCE BASELINE")

for key, value in persistence_metrics.items():

    if key != "model":
        print(f"{key}: {value:.4f}")

# =====================================================
# 9. DEFINE MACHINE LEARNING MODELS
# =====================================================

models = {

    "dummy_baseline": DummyRegressor(
        strategy="mean"
    ),

    "linear_regression": LinearRegression(),

    "random_forest": RandomForestRegressor(
        n_estimators=100,
        max_depth=12,
        min_samples_leaf=10,
        max_features=0.8,
        n_jobs=2,
        random_state=RANDOM_STATE
    )
}

best_model_name = None
best_pipeline = None
best_mae = np.inf

# =====================================================
# 10. TRAIN AND VALIDATE MODELS
# =====================================================

for model_name, estimator in models.items():

    print("\n" + "=" * 65)
    print("TRAINING:", model_name.upper())
    print("=" * 65)

    pipeline = Pipeline([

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
        ),

        (
            "regressor",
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

    predictions = np.clip(
        predictions, 0, 1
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

    # Save validation predictions

    prediction_report = pd.DataFrame({

        "user_id":
            validation_df["user_id"].values,

        "actual_compliance":
            y_validation.values,

        "predicted_compliance":
            predictions,

        "absolute_error":
            np.abs(
                y_validation.values - predictions
            )
    })

    prediction_report.to_csv(
        REPORT_DIR /
        f"{model_name}_validation_predictions.csv",
        index=False
    )

    # Select the learned model with lowest MAE

    if model_name != "dummy_baseline":

        if metrics["mae"] < best_mae:

            best_mae = metrics["mae"]

            best_model_name = model_name

            best_pipeline = pipeline

# =====================================================
# 11. CREATE MODEL COMPARISON REPORT
# =====================================================

results_df = pd.DataFrame(
    results
).sort_values(
    "mae",
    ascending=True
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
# 12. COMPARE AGAINST BASELINES
# =====================================================

if best_pipeline is None:
    raise ValueError("No trained model available")

dummy_mae = float(
    results_df.loc[
        results_df["model"].eq("dummy_baseline"),
        "mae"
    ].iloc[0]
)

persistence_mae = float(
    persistence_metrics["mae"]
)

strongest_baseline_mae = min(
    dummy_mae,
    persistence_mae
)

baseline_passed = bool(
    best_mae < strongest_baseline_mae
)

print("\nBASELINE COMPARISON")

print("Dummy MAE:", round(dummy_mae, 4))

print(
    "Persistence MAE:",
    round(persistence_mae, 4)
)

print(
    "Best learned model MAE:",
    round(best_mae, 4)
)

print(
    "Outperformed both baselines:",
    baseline_passed
)

# =====================================================
# 13. SAVE BEST LEARNED MODEL
# =====================================================

model_path = (
    MODEL_DIR /
    "dietary_compliance_model.joblib"
)

joblib.dump(
    best_pipeline,
    model_path,
    compress=3
)

# =====================================================
# 14. SAVE MODEL METADATA
# =====================================================

metadata = {

    "project": "NutriCare AI",

    "model_name": best_model_name,

    "model_task":
        "Synthetic next-week dietary compliance prediction",

    "target": TARGET,

    "feature_columns": feature_columns,

    "excluded_empty_features": empty_features,

    "selection_metric": "mae",

    "validation_mae": float(best_mae),

    "dummy_baseline_mae": dummy_mae,

    "persistence_baseline_mae": persistence_mae,

    "outperformed_baselines": baseline_passed,

    "training_rows": len(X_train),

    "validation_rows": len(X_validation),

    "random_state": RANDOM_STATE,

    "prediction_min": 0,

    "prediction_max": 1,

    "clip_predictions_at_inference": True,

    "sklearn_version": sklearn.__version__,

    "data_source": "NutriRecIndia19M",

    "is_synthetic": True,

    "clinical_validation": False,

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
# 15. VERIFY SAVED MODEL
# =====================================================

loaded_model = joblib.load(
    model_path
)

sample = X_validation.head(10)

sample_predictions = np.clip(
    loaded_model.predict(sample),
    0,
    1
)

original_predictions = np.clip(
    best_pipeline.predict(sample),
    0,
    1
)

if not np.allclose(
    sample_predictions,
    original_predictions
):

    raise ValueError(
        "Saved model verification failed"
    )

sample_output = pd.DataFrame({

    "user_id":
        validation_df["user_id"]
        .head(10).values,

    "current_compliance_percent":
        (
            validation_df["health_compliance_rate"]
            .head(10).values * 100
        ).round(2),

    "actual_next_week_percent":
        (
            y_validation.head(10).values * 100
        ).round(2),

    "predicted_next_week_percent":
        (
            sample_predictions * 100
        ).round(2)
})

sample_output.to_csv(
    REPORT_DIR / "sample_predictions.csv",
    index=False
)

print("\nSAMPLE VALIDATION PREDICTIONS")

print(
    sample_output.to_string(index=False)
)

# =====================================================
# 16. FINAL TRAINING SUMMARY
# =====================================================

print("\n" + "=" * 65)
print("FINAL COMPLIANCE MODEL TRAINING SUMMARY")
print("=" * 65)

print("Best model:", best_model_name)

print(
    "Validation MAE:",
    round(best_mae, 4)
)

print(
    "Average error in percentage points:",
    round(best_mae * 100, 2)
)

print(
    "Dummy baseline MAE:",
    round(dummy_mae, 4)
)

print(
    "Persistence baseline MAE:",
    round(persistence_mae, 4)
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
        "WARNING: Learned model did not outperform "
        "both baselines. Do not deploy."
    )

print("\n" + "=" * 65)
print("COMPLIANCE MODEL TRAINING COMPLETED")
print("=" * 65)
