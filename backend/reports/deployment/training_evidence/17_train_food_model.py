
from pathlib import Path
import time
import json
import joblib
import pandas as pd
import numpy as np

from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer

from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    balanced_accuracy_score,
    roc_auc_score,
    average_precision_score,
    confusion_matrix,
    classification_report
)

# =====================================================
# NUTRICARE AI
# STEP 9.1 - FOOD RECOMMENDATION MODEL TRAINING
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

SPLIT_DIR = BASE_DIR / "data" / "splits" / "model1_food"
MODEL_DIR = BASE_DIR / "models" / "model1_food"
REPORT_DIR = BASE_DIR / "reports" / "training" / "model1_food"

MODEL_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

RANDOM_STATE = 42
TARGET = "ordered"

print("=" * 65)
print("NUTRICARE AI - FOOD MODEL TRAINING")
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

train_users = set(train_df["user_id"])
validation_users = set(validation_df["user_id"])

overlap = train_users.intersection(
    validation_users
)

if overlap:
    raise ValueError(
        "User leakage detected"
    )

print("\nUser leakage validation: SUCCESS")

# =====================================================
# 3. SELECT NUMERIC FEATURES
# =====================================================

numeric_candidates = [
    "age",
    "calculated_bmi",
    "recorded_condition_count",
    "condition_status_unknown",
    "has_hypertension",
    "has_type2_diabetes",
    "has_high_cholesterol",
    "has_prediabetes",
    "has_anemia",
    "has_obesity",
    "has_lactose_intolerance",
    "has_pcos",
    "has_ibs",
    "has_thyroid",
    "has_gluten_intolerance",
    "hour_sin",
    "hour_cos"
]

numeric_features = [
    col for col in numeric_candidates
    if col in train_df.columns
    and col in validation_df.columns
]

# =====================================================
# 4. SELECT CATEGORICAL FEATURES
# =====================================================

categorical_candidates = [
    "gender",
    "activity_level",
    "fitness_goal",
    "dietary_restrictions",
    "allergies",
    "cuisine_preferences",
    "dish_name",
    "cuisine_type",
    "context_time_of_day",
    "context_day",
    "context_season"
]

categorical_features = [
    col for col in categorical_candidates
    if col in train_df.columns
    and col in validation_df.columns
]

feature_columns = (
    numeric_features + categorical_features
)

if not feature_columns:
    raise ValueError(
        "No usable model features found"
    )

if "dish_name" not in feature_columns:
    raise ValueError(
        "Required dish_name feature missing"
    )

print("\nNUMERIC FEATURES")

for col in numeric_features:
    print(col)

print("\nCATEGORICAL FEATURES")

for col in categorical_features:
    print(col)

print("\nTotal input features:", len(feature_columns))

# =====================================================
# 5. CREATE MODEL INPUTS AND TARGETS
# =====================================================

X_train = train_df[feature_columns].copy()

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

for name, y in [
    ("Training", y_train),
    ("Validation", y_validation)
]:

    if set(y.unique()) != {0, 1}:
        raise ValueError(
            f"{name}: Invalid or missing target classes"
        )

y_train = y_train.astype(int)
y_validation = y_validation.astype(int)

# =====================================================
# 6. STANDARDIZE FEATURE DATA TYPES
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

# Remove numeric columns that are entirely
# missing in the training dataset.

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

print("\nExcluded empty numeric features:", empty_numeric)

# =====================================================
# 7. TARGET DISTRIBUTION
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

# =====================================================
# 8. CREATE PREPROCESSING PIPELINE
# =====================================================

def create_preprocessor():

    numeric_pipeline = Pipeline([
        (
            "imputer",
            SimpleImputer(strategy="median")
        ),
        (
            "scaler",
            StandardScaler()
        )
    ])

    categorical_pipeline = Pipeline([
        (
            "imputer",
            SimpleImputer(
                strategy="constant",
                fill_value="unknown"
            )
        ),
        (
            "encoder",
            OneHotEncoder(
                handle_unknown="ignore",
                min_frequency=5,
                sparse_output=True,
                dtype=np.float32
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
        remainder="drop",
        sparse_threshold=1.0
    )

# =====================================================
# 9. DEFINE ML MODELS
# =====================================================

models = {

    "dummy_baseline": DummyClassifier(
        strategy="prior"
    ),

    "logistic_regression": LogisticRegression(
        max_iter=1000,
        class_weight="balanced",
        solver="liblinear",
        random_state=RANDOM_STATE
    ),

    "random_forest": RandomForestClassifier(
        n_estimators=100,
        max_depth=15,
        min_samples_leaf=10,
        max_features="sqrt",
        class_weight="balanced_subsample",
        n_jobs=2,
        random_state=RANDOM_STATE
    )
}

# =====================================================
# 10. TRAIN AND VALIDATE EACH MODEL
# =====================================================

results = []

best_score = -np.inf
best_model_name = None
best_pipeline = None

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

    # Validation predictions

    predictions = pipeline.predict(
        X_validation
    )

    probabilities = pipeline.predict_proba(
        X_validation
    )[:, 1]

    # =================================================
    # 11. EVALUATE VALIDATION PERFORMANCE
    # =================================================

    metrics = {

        "model": model_name,

        "accuracy": accuracy_score(
            y_validation,
            predictions
        ),

        "balanced_accuracy": balanced_accuracy_score(
            y_validation,
            predictions
        ),

        "precision": precision_score(
            y_validation,
            predictions,
            zero_division=0
        ),

        "recall": recall_score(
            y_validation,
            predictions,
            zero_division=0
        ),

        "f1_score": f1_score(
            y_validation,
            predictions,
            zero_division=0
        ),

        "roc_auc": roc_auc_score(
            y_validation,
            probabilities
        ),

        "average_precision": average_precision_score(
            y_validation,
            probabilities
        ),

        "training_seconds": training_seconds
    }

    results.append(metrics)

    print("\nVALIDATION METRICS")

    for key, value in metrics.items():

        if key != "model":
            print(f"{key}: {value:.4f}")

    # =================================================
    # 12. SAVE CLASSIFICATION REPORT
    # =================================================

    report = classification_report(
        y_validation,
        predictions,
        output_dict=True,
        zero_division=0
    )

    pd.DataFrame(report).transpose().to_csv(
        REPORT_DIR /
        f"{model_name}_classification_report.csv"
    )

    matrix = confusion_matrix(
        y_validation,
        predictions,
        labels=[0, 1]
    )

    pd.DataFrame(
        matrix,
        index=["actual_0", "actual_1"],
        columns=["predicted_0", "predicted_1"]
    ).to_csv(
        REPORT_DIR /
        f"{model_name}_confusion_matrix.csv"
    )

    # =================================================
    # 13. SELECT BEST LEARNED MODEL
    # =================================================

    # Average precision is suitable for
    # imbalanced binary ranking tasks.

    score = metrics["average_precision"]

    if model_name != "dummy_baseline":

        if score > best_score:

            best_score = score
            best_model_name = model_name
            best_pipeline = pipeline

    del pipeline

# =====================================================
# 14. CREATE MODEL COMPARISON REPORT
# =====================================================

results_df = pd.DataFrame(
    results
).sort_values(
    "average_precision",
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
# 15. CHECK PERFORMANCE AGAINST BASELINE
# =====================================================

baseline_score = float(
    results_df.loc[
        results_df["model"].eq("dummy_baseline"),
        "average_precision"
    ].iloc[0]
)

if best_pipeline is None:
    raise ValueError(
        "No trained model available"
    )

baseline_passed = bool(
    best_score > baseline_score
)

print("\nBASELINE COMPARISON")
print("Baseline AP:", round(baseline_score, 4))
print("Best learned AP:", round(best_score, 4))
print("Outperformed baseline:", baseline_passed)

# =====================================================
# 16. SAVE BEST MODEL PIPELINE
# =====================================================

model_path = (
    MODEL_DIR /
    "food_recommendation_model.joblib"
)

joblib.dump(
    best_pipeline,
    model_path,
    compress=3
)

# =====================================================
# 17. SAVE MODEL METADATA
# =====================================================

metadata = {

    "project": "NutriCare AI",

    "model_name": best_model_name,

    "model_task":
        "Synthetic food ordering preference ranking",

    "target": TARGET,

    "numeric_features": numeric_features,

    "categorical_features": categorical_features,

    "feature_columns": feature_columns,

    "excluded_empty_features": empty_numeric,

    "selection_metric": "average_precision",

    "validation_average_precision":
        float(best_score),

    "baseline_average_precision":
        baseline_score,

    "outperformed_baseline":
        baseline_passed,

    "training_rows": len(X_train),

    "validation_rows": len(X_validation),

    "random_state": RANDOM_STATE,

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
# 18. VERIFY SAVED MODEL
# =====================================================

loaded_model = joblib.load(
    model_path
)

sample = X_validation.head(5)

sample_probabilities = (
    loaded_model.predict_proba(sample)[:, 1]
)

sample_output = pd.DataFrame({

    "dish_name":
        validation_df["dish_name"]
        .head(5)
        .values,

    "actual_ordered":
        y_validation.head(5).values,

    "preference_score":
        sample_probabilities.round(4)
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
# 19. FINAL SUMMARY
# =====================================================

print("\n" + "=" * 65)
print("FINAL FOOD MODEL TRAINING SUMMARY")
print("=" * 65)

print("Best model:", best_model_name)

print(
    "Validation average precision:",
    round(best_score, 4)
)

print(
    "Baseline average precision:",
    round(baseline_score, 4)
)

print(
    "Outperformed baseline:",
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
        "the baseline. Do not deploy."
    )

print("\n" + "=" * 65)
print("FOOD RECOMMENDATION MODEL TRAINING COMPLETED")
print("=" * 65)
